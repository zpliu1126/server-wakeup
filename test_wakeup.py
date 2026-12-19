import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch

import wakeup


class WakeTests(unittest.TestCase):
    def setUp(self):
        self.box = dict(name=wakeup.BOX, state="suspended", id="m_test")
        self.studio = Mock(status="Stopped")
        self.studio.name = wakeup.STUDIO
        self.team = self.enterContext(patch("wakeup.Teamspace"))
        self.team.return_value.studios = [self.studio]
        self.cli = self.enterContext(patch("wakeup.subprocess.run"))
        self.enterContext(patch.dict("os.environ", {
            "INSTABOX_API_KEY": "test-only", "LIGHTNING_API_KEY": "test-only",
            "LIGHTNING_TEAMSPACE": " " + wakeup.TEAMSPACE,
        }, clear=True))
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.enterContext(redirect_stderr(self.output))

    def invoke(self, *args, boxes=None):
        self.cli.return_value.stdout = json.dumps([self.box] if boxes is None else boxes)
        return wakeup.main(args)

    def test_default_and_dry_run_are_read_only(self):
        for args in ([], ["--dry-run"]):
            self.assertEqual(self.invoke(*args), 0)
            self.cli.assert_called_once()
            self.assertEqual(self.cli.call_args.args[0], ["instabox", "ls", "--json"])
            self.cli.reset_mock()
            self.studio.start.assert_not_called()
        self.team.assert_called_with(wakeup.TEAMSPACE)

    def test_apply_only_with_mocked_clients(self):
        for state, action in (("suspended", "resume"), ("stopped", "start")):
            self.box["state"] = state
            self.assertEqual(self.invoke("--apply"), 0)
            self.assertEqual(self.cli.call_args.args[0],
                             ["instabox", action, "m_test", "--no-wait"])
            self.studio.start.assert_called_once_with()
            self.studio.start.reset_mock()

    def test_skip_other_states(self):
        for state in ("running", "starting", "stopping", "failed", "unknown"):
            self.box["state"] = self.studio.status = state
            self.invoke("--apply")
            self.cli.assert_called_once()
            self.cli.reset_mock()
            self.studio.start.assert_not_called()

    def test_transition(self):
        self.box["desiredState"] = "running"
        self.studio.status = "Pending"
        self.assertEqual(self.invoke("--apply"), 0)
        self.cli.assert_called_once()
        self.studio.start.assert_not_called()

    def test_missing_or_duplicate(self):
        for n in (0, 2):
            self.team.return_value.studios = [self.studio] * n
            self.assertEqual(self.invoke("--apply", boxes=[self.box] * n), 1)
            self.cli.assert_called_once()
            self.cli.reset_mock()
            self.studio.start.assert_not_called()

    def test_error_does_not_leak_or_block_other_check(self):
        self.cli.side_effect = RuntimeError("test-only")
        self.assertEqual(self.invoke(), 1)
        self.assertNotIn("test-only", self.output.getvalue())
        self.assertIn(wakeup.STUDIO, self.output.getvalue())
