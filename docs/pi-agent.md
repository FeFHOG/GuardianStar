# 树莓派 5 部署指令 · 给现场 Agent

**只克隆 [Project-MethodBox/GuardianStar](https://github.com/Project-MethodBox/GuardianStar) 的 `main` 分支。** 首次安装只取下表中的文件。Pi 的入口是 `python -m hardware.guardian`。云端、管理站、Android 和模型训练都不在这个进程里。

| 要取的仓库路径 | 放到树莓派哪里 | 用途 |
| --- | --- | --- |
| [docs/field-guide/GuardianStar-Pi.tar.gz](field-guide/GuardianStar-Pi.tar.gz) | 解压到 `/opt/guardianstar` | 包含 `hardware/guardian/`、`hardware/voice/` 运行文件、`hardware/microphone.py`、`hardware/microphone.toml`、`check.py`、测试和 systemd 模板 |
| [deploy/SHA256SUMS](../deploy/SHA256SUMS) | 留在 `~/GuardianStar-src` | 核对这一份压缩包 |
| [本说明](pi-agent.md)、[当前接线表](interface_contract_v2_1.md)、[现场手册](field-guide/GuardianStar-field.pdf) | 留在 `~/GuardianStar-src/docs` | 操作、接线和排错 |

**可以直接把下面整段发给部署 Agent。**

> 你现在在我的树莓派 5 上。请用 Bash 从 https://github.com/Project-MethodBox/GuardianStar.git 的 main 分支稀疏克隆到 ~/GuardianStar-src。先读 https://github.com/Project-MethodBox/GuardianStar/blob/main/docs/pi-agent.md ，严格按其第 0 至 7 步执行。只取文中列出的 Pi 包、校验清单和说明文档。每步报告命令是否成功和脱敏后的证据。目标是 /opt/guardianstar、guardian 用户、独立虚拟环境、本机 RabbitMQ、127.0.0.1:8090 和 guardian-edge 开机自启。若发现已有部署，先走第 11 步，不要覆写或删除旧状态。不要打印密钥，不要修改引脚或启动配置，不要重启整机，不要触发 SOS，不要连接真实云端。没有 CAM2、GPS 或模型也先完成本机验收。第 8 至 10 步按我另行指定的项目执行。最后按第 12 步交付报告。

以下每步也可以单独发给 Agent。命令块在树莓派普通登录用户的 Bash 下执行。需要提权的命令已写出 `sudo`。有命令失败时先排查，禁止把未执行的步骤记作通过。若 Agent 每次执行都开启新终端，必须保留各块开头的 `cd`。

## 0. 检查机器，防止覆盖现有部署

**对 Agent 说**　“先确认这是目标树莓派、系统和 Python 符合要求，检查权限、剩余空间、端口和旧安装，只报告必要信息。”

~~~bash
tr -d '\0' </proc/device-tree/model && echo
uname -m
dpkg --print-architecture
grep -E '^(PRETTY_NAME|VERSION_CODENAME)=' /etc/os-release
python3 -c 'import sys; print(sys.version); assert sys.version_info >= (3,11)'
df -h /opt "$HOME"
free -h
id
sudo -v
systemctl is-active guardian-edge || true
systemctl cat guardian-edge >/dev/null 2>&1 && echo 'EXISTING SERVICE' || true
ls -ld "$HOME/GuardianStar-src" /opt/guardianstar /etc/systemd/system/guardian-edge.service 2>/dev/null || true
getent passwd guardian || true
sudo ss -ltnp | grep -E ':(8090|5672)\b' || true
~~~

**通过条件**　目标为 Pi 5、`aarch64` 和 `arm64`、Python ≥ 3.11，具备 sudo 权限和可用磁盘。建议基础安装前留出至少 2 GiB，不含模型。若是 32 位系统，请报告并暂停，不要自动刷卡。若只存在旧克隆，先验证它的远端和改动再复用，或换新目录。若有服务、安装目录、占用 8090 的进程或用途不明的同名账号，跳到第 11 步。已有 RabbitMQ 时先核实是否专用，避免读取或消费别的设备的消息。

## 1. 只克隆需要的部分

**对 Agent 说**　“不要下载全部论文、训练集和云端。按下面 5 个路径做稀疏检出，记录提交号并校验树莓派包。”

~~~bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y git ca-certificates
cd "$HOME"
git clone --branch main --single-branch --depth 1 --filter=blob:none --sparse \
  https://github.com/Project-MethodBox/GuardianStar.git GuardianStar-src
cd "$HOME/GuardianStar-src"
git sparse-checkout set --no-cone \
  '/docs/pi-agent.md' \
  '/docs/interface_contract_v2_1.md' \
  '/docs/field-guide/GuardianStar-field.pdf' \
  '/docs/field-guide/GuardianStar-Pi.tar.gz' \
  '/deploy/SHA256SUMS'
git branch --show-current
git rev-parse HEAD
test -s docs/pi-agent.md
grep -F '  docs/field-guide/GuardianStar-Pi.tar.gz' deploy/SHA256SUMS | sha256sum -c -
tar -tzf docs/field-guide/GuardianStar-Pi.tar.gz
~~~

**通过条件**　分支为 `main`，包校验显示 `OK`，列表中有 `hardware/guardian/__main__.py`、`hardware/voice/requirements.txt` 和 `check.py`。本版包的 SHA-256 为 `b10a98b87f000148ad877265fc678f5812da573a572c6bee4afc4515f1f95043`。只在同一提交下匹配包与清单。稀疏副本里不要运行要求完整仓库的 `deploy/verify.py`。

**没有 GitHub 网络时**　可在联网电脑执行同一段 Git 命令，把 `docs` 与 `deploy` 按原目录结构复制到 Pi 的 `~/GuardianStar-src`，一并记录来源提交号。断网时还需准备同架构系统包和 Python 轮子。只有程序压缩包时无法完成全新系统的离线安装。

## 2. 准备系统依赖和消息总线

**对 Agent 说**　“安装 Pi 端系统依赖并验证本机 RabbitMQ，先检查是否有其他程序的队列或积压消息。”

~~~bash
set -euo pipefail
sudo apt-get install -y python3-venv python3-pip rabbitmq-server alsa-utils \
  espeak-ng i2c-tools sqlite3 curl unzip psmisc
sudo systemctl enable --now rabbitmq-server
sudo rabbitmq-diagnostics -q ping
sudo rabbitmqctl list_queues -p / name messages consumers
~~~

**通过条件**　RabbitMQ 响应 ping。程序默认连接 `amqp://127.0.0.1:5672/%2F`，对应虚拟主机 `/`。若已有业务队列，先核对归属和凭据，不能清空队列。不要向公网开放 AMQP。启动失败可查看 `sudo journalctl -u rabbitmq-server -n 50 --no-pager`，仅汇报脱敏错误。

## 3. 创建运行账号并写入程序

**对 Agent 说**　“首次安装请创建专用 guardian 系统用户，校验完成后解压到 /opt/guardianstar，记录版本。不要把登录用户改名。”

~~~bash
set -euo pipefail
cd "$HOME/GuardianStar-src"
test ! -e /opt/guardianstar
test ! -e /etc/systemd/system/guardian-edge.service
if ! getent passwd guardian >/dev/null; then
  sudo useradd --system --user-group --create-home --home-dir /var/lib/guardianstar \
    --shell /usr/sbin/nologin guardian
fi
for group in audio dialout i2c; do
  if getent group "$group" >/dev/null; then sudo usermod -aG "$group" guardian; fi
done
id guardian
sudo install -d -m 0750 -o guardian -g guardian /opt/guardianstar
sudo -u guardian tar --no-same-owner --no-same-permissions -xzf - -C /opt/guardianstar \
  < docs/field-guide/GuardianStar-Pi.tar.gz
git rev-parse HEAD | sudo tee /opt/guardianstar/REVISION >/dev/null
sudo -u guardian test -s /opt/guardianstar/hardware/guardian/__main__.py
sudo -u guardian test -s /opt/guardianstar/hardware/voice/requirements.txt
sudo -u guardian test -s /opt/guardianstar/check.py
~~~

**通过条件**　运行目录下直接出现 `hardware` 和 `check.py`，中间没有多余目录层级。离线拷贝没有 `.git` 时，用联网机器记录的提交号写入 `REVISION` 替代 `git rev-parse HEAD` 那行。以下使用 `sudo -u guardian -H` 执行，普通登录用户不必拥有运行目录访问权。

## 4. 建立虚拟环境并验证软件

**对 Agent 说**　“只安装设备端 requirements，跑依赖检查、单元测试和两条无副作用的模拟输入，失败就定位原因。”

~~~bash
set -euo pipefail
sudo -u guardian -H bash -eu <<'PI'
cd /opt/guardianstar
umask 077
python3 -m venv .venv
.venv/bin/python -m pip install -r hardware/guardian/requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c 'import pika, serial, cryptography, bleak, vosk, smbus2, webrtcvad; from google.transit import gtfs_realtime_pb2'
.venv/bin/python -m unittest discover -s hardware/guardian/tests
.venv/bin/python -m hardware.guardian.integration_demo nav-context
.venv/bin/python -m hardware.guardian.integration_demo visual-degraded
PI
~~~

**通过条件**　依赖检查无冲突，当前版本 10 项测试通过，两个样例分别包含 `contract_version` 和 `VISUAL_STATUS`。此时并未向 RabbitMQ 投递。诊断缺轮子时记录 `uname -m`、Python 版本及具体包名，不要跳过必需依赖或使用 `sudo pip`。需要离线安装时，在同架构、同 Python 版本联网环境提前执行 `python -m pip wheel -w wheels -r hardware/guardian/requirements.txt`，复制至 Pi 可读目录后，用 `.venv/bin/python -m pip install --no-index --find-links /实际路径/wheels -r hardware/guardian/requirements.txt` 代替联网安装行。

## 5. 首次安全配置

**对 Agent 说**　“只监听本机，保留云地址、GPS 和 CAM 串口为空。生成随机 CAM 令牌写入私有文件，不要在聊天或命令输出里展示。”

~~~bash
set -euo pipefail
sudo -u guardian -H bash -eu <<'PI'
cd /opt/guardianstar
umask 077
.venv/bin/python - <<'PY'
from pathlib import Path
import secrets, tomllib
base = Path("hardware/guardian")
cfg = tomllib.loads((base / "settings.toml").read_text())
assert cfg["edge"]["listen_host"] == "127.0.0.1"
assert cfg["edge"]["listen_port"] == 8090
assert not cfg["edge"]["cloud_url"]
assert not cfg["cam_uart"]["serial_device"] and not cfg["gps"]["serial_device"]
assert not cfg["compass"]["enabled"] and not cfg["heart_rate"]["address"]
target = base / "local.toml"
if not target.exists():
    template = (base / "local.example.toml").read_text()
    with target.open("x") as out:
        out.write(template.replace('cam_token = ""', 'cam_token = "' + secrets.token_hex(32) + '"'))
assert len(tomllib.loads(target.read_text())["cam_token"]) >= 24
print("Local configuration OK")
PY
chmod 600 hardware/guardian/local.toml
mkdir -p hardware/guardian/state
chmod 700 hardware/guardian/state
PI
~~~

**通过条件**　显示 `Local configuration OK`。默认 `audio.output = "cam"`，没有 CAM2 时无需追求声音输出。`local.toml` 没有 DeepSeek 字段，语音密钥另放在 `hardware/voice/local.toml`。首次本地验收不需要外部账号或模型。

## 6. 安装 systemd 服务，验证启动和鉴权

**对 Agent 说**　“用随包模板启动服务，先别设开机启动。验证运行身份、端口、未授权请求和已授权请求。”

~~~bash
set -euo pipefail
sudo install -m 0644 /opt/guardianstar/hardware/guardian/deploy/guardian-edge.service \
  /etc/systemd/system/guardian-edge.service
sudo systemd-analyze verify /etc/systemd/system/guardian-edge.service
sudo systemctl daemon-reload
sudo systemctl start guardian-edge
for i in {1..30}; do
  if sudo -u guardian -H bash -c 'cd /opt/guardianstar && .venv/bin/python check.py status' 2>/dev/null; then break; fi
  sleep 1
done
sudo systemctl is-active guardian-edge
sudo systemctl show guardian-edge -p User -p WorkingDirectory -p NRestarts
sudo ss -ltnp | grep '127.0.0.1:8090'
code=$(curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/v1/navigation/context)
echo "Anonymous request = $code"
test "$code" = 401
sudo -u guardian -H bash -c 'cd /opt/guardianstar && .venv/bin/python check.py status'
~~~

**通过条件**　`active`、`User=guardian`、`WorkingDirectory=/opt/guardianstar`，重启数不持续增加。匿名请求为 401，带本机令牌的检查输出 `HTTP OK 2.1`。无 GPS 时 `GPS False` 正常。若未通过，运行 `sudo journalctl -u guardian-edge -n 80 --no-pager` 检查路径、权限、TOML 和端口，先修复问题再继续。不要并行启动第二个设备进程。

## 7. 验证消息回路，再设开机启动

**对 Agent 说**　“仅在全新、未接真实硬件的独立台架，用模拟的视觉降级消息测试消息总线。不要触发 SOS 或调用真实导航。确认消费成功后再设开机自启。”

~~~bash
set -euo pipefail
sudo rabbitmqctl list_queues -p / name consumers messages
sudo -u guardian -H bash -eu <<'PI'
cd /opt/guardianstar
.venv/bin/python - <<'PY'
import json, subprocess, sys, time
from pathlib import Path
import tomllib, os
from urllib.request import Request, build_opener, ProxyHandler
local = tomllib.loads(Path("hardware/guardian/local.toml").read_text())
env = dict(os.environ)
env["GUARDIANSTAR_AMQP_URL"] = local.get("amqp_url", "amqp://127.0.0.1:5672/%2F")
cmd = [sys.executable, "-m", "hardware.guardian.integration_demo", "visual-degraded", "--publish"]
sent = json.loads(subprocess.check_output(cmd, env=env))
req = Request("http://127.0.0.1:8090/v1/obstacles/status",
              headers={"Authorization": "Bearer " + local["cam_token"]})
client = build_opener(ProxyHandler({}))
for _ in range(20):
    with client.open(req, timeout=3) as response:
        item = json.load(response).get("visual") or {}
    if item.get("state") == "DEGRADED" and item.get("timestamp_ms") == sent["slots"]["timestamp_ms"]:
        print("RabbitMQ -> Pi -> HTTP OK")
        break
    time.sleep(0.5)
else:
    raise SystemExit("Missing matching event. Inspect the integration queue and service logs.")
PY
PI
sudo systemctl enable guardian-edge
sudo systemctl is-enabled guardian-edge
sudo systemctl is-active guardian-edge
~~~

**通过条件**　`guardianstar.app.device-integration` 有消费者，显示 `RabbitMQ -> Pi -> HTTP OK`、`enabled`、`active`。此测试会保存一条模拟的 `DEGRADED` 状态，直到有更新的视觉状态覆盖。禁止在已投入使用的设备上发送。导航队列由外部模块消费，未接入时不要把无导航消费者当作设备服务故障。到这里已完成基础部署，真实硬件、云端和小模型分别验收。

## 8. 可选 · 接 CAM2 和传感器

**对 Agent 说**　“现在只检查硬件映射和设备权限。请把实际可用的端口告诉我，未经接线确认不要写引脚，不要修改串口控制台或重启。”

~~~bash
id guardian
ls -l /dev/serial* /dev/ttyAMA* /dev/i2c-* 2>/dev/null || true
command -v pinctrl && pinctrl get 14-15
command -v pinctrl && pinctrl get 2-3
ip -brief address
aplay -l
~~~

1. 现场人员先按 [手册](field-guide/GuardianStar-field.pdf) 和 [接线表](interface_contract_v2_1.md) 核对接线。Pi 物理 8、10 是 CAM U2 的候选串口，不能同时给 GPS。ATGM332D 接收端和 HC-SR04 Echo 回路仍需硬件负责人确认，未确认不接入。禁止猜测串口设备名。
2. 在 Pi 执行 `sudoedit /opt/guardianstar/hardware/guardian/settings.toml`。仅有串口时，填 `[cam_uart]` 下的 `serial_device`，按双方实际设置核对 115200。仅当 I²C 地址与总线已验证，再启用 `[compass]`。GPS 使用独立串口，保持未接入的一端为空。
3. 传音频、画面和播报需要专用 IP 通道。确认网络隔离后，Pi 的 `[edge] listen_host` 填 Pi 在此链路上的实际地址，`[audio] output` 保持 `"cam"`。将已生成的 `cam_token` 经可信私密渠道配置到 CAM2，勿在聊天中转发。Pi 修改后执行 `sudo systemctl restart guardian-edge`，再运行第 6 步末行的授权检查。地址更改后匿名检查也需使用新地址。
4. **在 CAM2 上** 解压同一程序包，准备 Python 3.11、MaixPy、aplay 和按需安装的 pyserial。在解压目录复制 `hardware/guardian/cam.example.toml` 为 `hardware/guardian/cam.local.toml`，权限 600。填写 `edge_url`、`cam_token` 和核实后的 `[bridge_uart] serial_device`。执行 `python3 check.py cam`，再运行 `python3 -m hardware.guardian.cam2_agent hardware/guardian/cam.local.toml`。不要把 CAM 服务装到树莓派。
5. 若需音频测试，先停止占用麦克风的 CAM 进程，经现场人员同意后在 CAM2 运行 `python3 check.py mic`。`python3 check.py wav` 会把录音发给 Pi，有在线转写配置时可能继续发送给外部服务。未取得授权时只做连接检查。

## 9. 可选 · 语音与云服务

**对 Agent 说**　“检查现有配置项是否齐全，报告是否存在和连接状态，绝不回显密钥。没有实际值的项目标为未配置。”

- **设备接云**。由云端管理员提供 HTTPS 根地址、设备编号和专用 `DeviceToken`。前两项进入 `hardware/guardian/settings.toml` 的 `[edge] cloud_url` 与 `device_id`。令牌进入 `hardware/guardian/local.toml` 的顶层 `device_token`。不要使用家属令牌。检查服务器 `/health`，随后在管理站核对该设备的最新心跳。
- **在线语音**。由操作员通过私密配置工具创建 `/opt/guardianstar/hardware/voice/local.toml`，属主 `guardian:guardian`，权限 600。在 `[deepseek]` 段填写 `api_key`。主服务启动时读取此文件。单独的 `hardware.voice --dry-run` 可能联网，仅用于批准的测试文本。先确认服务方转写接口可用。
- **离线关键词**。将兼容的 Vosk 中文模型解压到运行账号可读的位置，在 `[audio] vosk_model_dir` 填绝对路径。仅安装 Python 包不会自动取得识别模型。未配置硬件时可先跳过。
- 更改后执行 `sudo systemctl restart guardian-edge` 和 `sudo -u guardian -H bash -c 'cd /opt/guardianstar && .venv/bin/python check.py status'`。检查日志有无同步失败，不发送真实警情。管理后台和 Cloud 在服务器上安装，参见 [仓库首页](../README.md#cloud)。

## 10. 可选 · 只取 0.5B 模型做独立推理

**对 Agent 说**　“基础服务通过后，先报告内存、存储和 ARM64 PyTorch 兼容情况。若我要求试跑 q25，只下载 V3 推理必需文件和对应固定版本底座，在独立虚拟环境测试，不接消息总线。”

以下在 Pi 登录用户下运行。先确认网络、磁盘和内存预算。仅做增量检出，保留前面五个路径。没有稳定的 ARM64 依赖或内存不足时，在开发机验证模型，保持 Pi 原有服务运行。

~~~bash
set -euo pipefail
cd "$HOME/GuardianStar-src"
git sparse-checkout add --no-cone \
  '/hardware/edge_router/v3/network.py' \
  '/hardware/edge_router/v3/prefetch.py' \
  '/hardware/edge_router/v3/requirements.txt' \
  '/hardware/edge_router/v3/weights/q25/'
grep -F '  hardware/edge_router/v3/weights/q25/' deploy/SHA256SUMS | sha256sum -c -
python3 -m venv "$HOME/guardian-model-env"
source "$HOME/guardian-model-env/bin/activate"
cd hardware/edge_router/v3
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
export HF_HOME="$HOME/.cache/guardianstar-hf"
python prefetch.py q25
HF_HUB_OFFLINE=1 python network.py weights/q25 "带我回家"
~~~

**通过条件**　两项文件校验通过，推理输出包含 `intent`、`slots`、`score`、`requires_review` 的 JSON。预取会联网下载第三方 Qwen2.5-0.5B-Instruct 底座。输出只是候选，不得触发真实操作。仅模型试验失败时单独记录，不要卸载设备服务。需要比较 0.8B 时另取 `weights/q35/`，把相应校验、预取和推理参数同步改为 `q35`。

## 11. 已有安装、更新与回滚

**对 Agent 说**　“先查原部署的版本、服务身份和状态目录。不要修改旧代码、密钥或数据库。若这次只要求首次安装，发现旧实例就先给出差异和迁移方案。”

1. 只读检查 `sudo systemctl show guardian-edge -p User -p WorkingDirectory -p FragmentPath`、`sudo cat /opt/guardianstar/REVISION` 和 `git -C "$HOME/GuardianStar-src" status --short`。旧版本没有 REVISION 时记录未知。不要打印私有 TOML。检查是否有未处理的告警，实际运行中的设备须先安排维护窗口。
2. 将新版本按第 1 步克隆到单独目录，例如 `~/GuardianStar-next`，校验新包。只有确认允许升级且没有进行中的安全任务时，才停旧服务。以下命令仅适用于路径、用户和模板都与本文一致的旧安装。自定义状态目录和 systemd 覆盖项应另外备份。
3. 停机后制备仅 root 能访问的快照。保留整套代码、虚拟环境、`local.toml`、`device.sqlite3`、`graph.sqlite3` 与配套的 `graph.key`。如使用外部目录，先备份它们。备份不得加入 Git。

~~~bash
set -euo pipefail
backup="/var/backups/guardianstar-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 0700 "$backup"
sudo systemctl stop guardian-edge
sudo cp -a /opt/guardianstar "$backup/app"
sudo cp -a /etc/systemd/system/guardian-edge.service "$backup/unit"
sudo test -f "$backup/app/hardware/guardian/settings.toml"
echo "$backup"
~~~

4. 记录备份路径。保留旧目录副本，在同一绝对路径重新建环境，避免移动虚拟环境后解释器路径失效。沿用 `guardian` 用户。按第 3 步的解压段、第 4 步安装和测试，逐项合并新版设置，恢复旧私有配置和完整状态目录，禁止重建已有密钥。升级时不要执行首次配置或覆盖真实视觉状态的模拟测试。启动后检查 HTTP、队列、心跳和错误日志。
5. 如升级失败，停止新服务，保留失败目录，不要覆盖其未同步数据。下例适用于维护期间没有新增真实数据的情况。把 `BACKUP` 换成刚才记录的确切路径。

~~~bash
set -euo pipefail
BACKUP=/var/backups/guardianstar-YYYYMMDD-HHMMSS
sudo test -f "$BACKUP/app/hardware/guardian/settings.toml"
sudo test -f "$BACKUP/unit"
sudo systemctl stop guardian-edge
failed="/opt/guardianstar-failed-$(date +%Y%m%d-%H%M%S)"
sudo test ! -e "$failed"
sudo mv /opt/guardianstar "$failed"
sudo cp -a "$BACKUP/app" /opt/guardianstar
sudo cp -a "$BACKUP/unit" /etc/systemd/system/guardian-edge.service
sudo systemctl daemon-reload
sudo systemctl start guardian-edge
sudo -u guardian -H bash -c 'cd /opt/guardianstar && .venv/bin/python check.py status'
~~~

首次安装未通过且没有旧版本时，执行 `sudo systemctl disable --now guardian-edge` 停止该服务，保留现场排查。不要清除 RabbitMQ 数据、删除状态目录或重装系统。

## 12. 给现场负责人的验收报告

**对 Agent 说**　“按下表逐项回报，区分已通过、失败和未做。只给出脱敏证据，不要粘贴配置文件或完整日志。”

| 检查项 | 应报告的内容 |
| --- | --- |
| 来源 | 仓库、分支、实际提交号、程序包 SHA-256 |
| 环境 | Pi 型号、系统、架构、Python 版本、剩余存储 |
| 安装 | 运行账号、安装目录、依赖检查和测试通过数 |
| 守护进程 | active、enabled、重启次数、监听范围 |
| 接口 | 未授权响应码、授权 HTTP 版本、定位是否有效 |
| RabbitMQ | ping、集成队列消费者数、模拟消息时间戳能否对应 |
| 单独验收 | CAM2、串口、指南针、GPS、语音、云心跳、q25 各自的状态 |
| 尚未完成 | 阻塞原因、下一步命令、需要人工确认的接线或配置项、备份路径 |

验收结论应明确区分“Pi 本机部署完成”和“硬件及云端联调完成”。只验证了本机时，不要宣称整机已具备导航、避障或救援能力。
