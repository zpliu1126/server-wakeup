"""Check two existing servers. Only --apply permits a wake request."""
import argparse
import json
import os
import subprocess
import sys

from lightning_sdk import Teamspace

BOX = "instabox"
STUDIO = "bold-galois-661"
TEAMSPACE = "lzp19961126-org/general"


def instabox(*args):
    return subprocess.run(
        ["instabox", *args], check=True, capture_output=True, timeout=60,
        env={**os.environ, "INSTABOX_NO_TELEMETRY": "1"},
    ).stdout


def check_box():
    boxes = json.loads(instabox("ls", "--json"))
    box, = [item for item in boxes if item["name"] == BOX]
    state = box["state"].lower()
    action = {"suspended": "resume", "stopped": "start"}.get(state)
    if action and (box.get("operationId") or box.get("desiredState", state) != state):
        return "transitioning", None
    if action:
        machine_id = box["id"]
        if not machine_id or not machine_id.startswith("m_"):
            raise ValueError("Invalid machine ID")
        return state, lambda: instabox(action, machine_id, "--no-wait")
    return state, None


def check_studio():
    if os.getenv("LIGHTNING_TEAMSPACE", TEAMSPACE).strip() != TEAMSPACE:
        raise ValueError("Unexpected teamspace")
    studio, = [s for s in Teamspace(TEAMSPACE).studios if s.name == STUDIO]
    state = str(studio.status).lower()
    return state, studio.start if state in {"stopped", "suspended"} else None


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="只读检查（默认）")
    mode.add_argument("--apply", action="store_true", help="实际唤醒，可能产生费用")
    apply = parser.parse_args(argv).apply
    print("APPLY" if apply else "DRY-RUN")
    result = 0
    for name, key, check in (
        (BOX, "INSTABOX_API_KEY", check_box),
        (STUDIO, "LIGHTNING_API_KEY", check_studio),
    ):
        if not os.getenv(key):
            print(f"{name}: 缺少 {key}，跳过", file=sys.stderr)
            result = 1
            continue
        phase = "查询"
        try:
            state, wake = check()
            if wake is not None:
                if apply:
                    phase = "唤醒"
                    wake()
                    print(f"{name}: {state}，已提交唤醒请求")
                else:
                    print(f"{name}: {state}，计划唤醒（未执行）")
            elif state in {"running", "starting", "stopping", "suspending",
                           "resuming", "pending", "transitioning"}:
                print(f"{name}: {state}，跳过")
            else:
                print(f"{name}: 未知或异常状态，跳过", file=sys.stderr)
                result = 1
        except Exception as exc:
            # SDK errors and subprocess output may contain sensitive data.
            print(f"{name}: {phase}失败 ({type(exc).__name__})", file=sys.stderr)
            result = 1
    return result


if __name__ == "__main__":
    sys.exit(main())
