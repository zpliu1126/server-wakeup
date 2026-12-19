# server-wakeup

每次运行检查两个现有资源。默认只读，不创建服务器，不设置定时任务。脚本仅在明确传入 `--apply` 时发出唤醒请求，可能产生费用。

| 目标 | 查询方式 | 挂起时 | 停止时 |
| --- | --- | --- | --- |
| InstaBox · `instabox` | `instabox ls --json` | 按 ID 执行 resume | 按 ID 执行 start |
| Lightning AI · `bold-galois-661` | 官方 Python SDK 的 Teamspace.studios 和 Studio.status | 若返回 suspended，调用 start | 调用 start，沿用保存的机型 |

## 配置 Codex 云环境

1. 创建或选择名为 `server-wakeup` 的云环境，关联 GitHub 仓库 `zpliu1126/server-wakeup` 的 `main` 分支。使用现有检出目录 `/workspace/server-wakeup`。每个云任务已隔离，无需另建 Git worktree。
2. 使用 Linux x86_64，准备 Python 3.11+（含 venv 和 pip）、Node.js 和 npm、Bash、curl、tar、xz、sha256sum 和 GNU coreutils。
3. 在网络设置中保留现有软件源预设。安装需要访问 GitHub、发布包下载域名、npm 和 PyPI，常用域名包括 `github.com`、`release-assets.githubusercontent.com`、`registry.npmjs.org`、`pypi.org` 和 `files.pythonhosted.org`。运行时允许访问下表两个 API 域名。
4. 通过环境设置填写 Secret，每个密钥仅绑定对应的 HTTPS 域名。不要将密钥放进代码、对话、日志或安装脚本。

| 环境变量 | 类型 | 目标域名或配置值 |
| --- | --- | --- |
| `INSTABOX_API_KEY` | Secret | `api.instabox.sh` |
| `LIGHTNING_API_KEY` | Secret | `platform.lightning.ai` |
| `LIGHTNING_TEAMSPACE` | 普通变量 | `lzp19961126-org/general` |

Teamspace 未设置时使用表中的默认值。首尾空白会被去除，其他 Teamspace 将被拒绝。脚本只读取环境变量，不会加载 .env。

### 安装和重建

在云环境的安装脚本字段中可直接粘贴 [setup.sh](setup.sh) 的完整内容，或在仓库已检出后调用以下命令。

```bash
cd /workspace/server-wakeup
bash setup.sh
```

安装脚本会校验下载的 CLI，将 InstaBox 0.8.817 和 Lightning CLI 2026.12.16 安装到 `~/.local/bin`，覆盖这两个同名程序。随后创建或复用项目的 `.venv`，从 [requirements.txt](requirements.txt) 安装 `lightning-sdk==2026.12.16`，检查依赖并运行模拟测试。安装阶段无需云服务密钥。其他检出路径可在仓库根目录执行 `bash setup.sh "$PWD"`。

### 启动说明（start_skill）

在环境的启动说明中使用以下规则。无需启动后台服务。

- 使用现有检出目录，除非用户明确要求，不创建 Git worktree。将 `$HOME/.local/bin` 放在 PATH 最前面。
- 使用下方的本地检查命令验证依赖。缺少依赖时重跑安装脚本。密钥只检查是否存在。
- 使用 InstaBox CLI 和 Lightning 官方 Python SDK 查询。默认 dry-run，按名称汇报状态。只有用户明确要求实际唤醒两个目标时才使用 `--apply`。仅授权单台时禁止运行双目标写入命令。

## 验证与使用

本地检查不访问两家云服务。单元测试中的写入操作全部使用模拟对象。

```bash
cd /workspace/server-wakeup
export PATH="$HOME/.local/bin:$PATH"
instabox --version
.venv/bin/python -c 'from lightning_sdk import Teamspace, Studio'
.venv/bin/python -m unittest -v
```

只读查询会访问真实 API。省略参数与传入 `--dry-run` 效果相同。

```bash
.venv/bin/python wakeup.py --dry-run
```

确认要实际唤醒两个目标中符合条件的服务器后，才运行以下命令。

```bash
.venv/bin/python wakeup.py --apply
```

InstaBox 使用 `--no-wait`。请求已提交不代表服务器已经就绪，稍后用 dry-run 复查。请避免并发运行多个写入任务。运行中和过渡状态会跳过。资源缺失、重名、状态异常或请求失败时脚本返回 1，另一平台仍独立处理。出现部分失败时先查状态，避免盲目重复写入。

### 在后续对话中使用

审核配置并由环境所有者发布后，在 Codex 新建云端任务，选择 `server-wakeup` 环境和对应仓库。首次使用时先确认 SDK、密钥绑定和只读查询都可用。发布本身不会定时运行脚本。

- 只读示例：“请在 server-wakeup 中运行 dry-run，汇报两台服务器状态，不要实际唤醒。”
- 实际执行示例：“请对两个目标运行 wakeup.py --apply，只唤醒已挂起或停止的服务器，然后只读复查。”

### 排查问题

- 无法导入 lightning_sdk 时，检查是否使用了项目的 `.venv/bin/python`。系统 Python 可能没有安装 SDK。
- Lightning CLI 与 Python SDK 的网络行为可能不同。脚本使用 SDK，通过 dry-run 验证认证。直接用 GET 打开令牌地址产生的 403 无法判断密钥是否有效。
- 查询失败时先确认 Secret 已注入当前任务、授权域名匹配、Teamspace 和资源名正确。不要输出密钥或完整认证响应，不要关闭 TLS 验证。
