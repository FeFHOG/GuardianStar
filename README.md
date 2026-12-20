# GuardianStar · 守护星

**在树莓派上交给 Agent 部署，请直接打开 [树莓派部署指令](docs/pi-agent.md)。** 第一段可直接复制给 Agent，首次只取 5 个路径。

面向老人出行与家庭照护的软硬件项目。树莓派 5 负责语音、消息分发和设备状态，松果 CAM2 负责采集与播放。ASP.NET Core 云服务连接家属 Android 应用和管理后台。仓库还包含中文指令路由的三代训练材料、模型权重和复现实验。

**第一次到现场，请先下载 [现场操作手册 PDF](docs/field-guide/GuardianStar-field.pdf) 和 [树莓派程序包](docs/field-guide/GuardianStar-Pi.tar.gz)。** 手册包含系统写入、网络、接线、逐项通电、调试和验收顺序。开发前先看 [2.1 接线与接口约定](docs/interface_contract_v2_1.md)，旧版接线与麦克风文档仅供追溯。

| 目的 | 从这里开始 |
| --- | --- |
| 现场离线携带 | [现场资料合包](docs/field-guide/GuardianStar-field-kit.zip) · [校验清单](deploy/SHA256SUMS) |
| 看后台效果，无需硬件或密钥 | [本地演示](#demo) · [管理站配置](docs/admin.md) |
| 跑端侧小模型 | [V3 推理](#model) · [0.5B 权重](hardware/edge_router/v3/weights/q25) · [0.8B 权重](hardware/edge_router/v3/weights/q35) · [原始实验包](hardware/edge_router/v3/v3.zip) |
| 部署设备与应用 | [Pi 和 CAM2](#edge) · [云服务包](deploy/GuardianStar-Cloud.zip) · [管理后台包](deploy/GuardianStar-Admin.zip) · [家属端](#android) |
| 松果CAM 守护星首页与导航 | [software/carestar](software/carestar/README.md) · [界面设计稿](software/carestar/design/main.mxgp) |
| 接手导航或视觉 | [分工与交接](docs/integration_handoff.md) · [协议校验代码](hardware/guardian/integration.py) · [模拟数据](hardware/guardian/integration_demo.py) |
| 研究与复现 | [项目 ERD](docs/erd.pdf) · [架构教程](docs/edge-tutorial/tutorial.pdf) · [预印本](docs/edge-paper/article.pdf) · [实验索引](#research) |

## 运行边界

- 当前设备服务通过 [应用表](hardware/voice/applications.toml) 和 [语音路由器](hardware/voice/intent_router.py) 校验请求。配置 DeepSeek 后可尝试在线识别和转写。转写依赖相应服务接口可用，需用实际账号单独验证。Vosk 用于配置后的离线关键词处理。
- [端侧模型](hardware/edge_router) 已训练并存档，可独立输入文本，返回候选意图和槽位。`python -m hardware.guardian` **不会自动加载这些权重**。目前没有树莓派实机推理、量化速度或整机可靠性结论。
- 导航 API 与适老化转译、视觉定位与超声测距避障由其他成员实现。仓库提供消息协议、数据样例和周边模块。模拟输出不能证明导航、避障或紧急响应可用。
- 位置、录音、画面、联系人和健康读数可能涉及隐私。联调使用模拟数据，真实部署前确认授权、权限隔离、传输加密、保存期限和删除流程。请勿将原型作为唯一求助渠道。

## 1. 取得项目并验证

下文以 Linux Bash 为例，除另有说明外，从仓库根目录运行。校验使用 Python 3.11 及以上版本的标准库，无需 GPU、网络或 API 密钥。

~~~bash
git clone https://github.com/Project-MethodBox/GuardianStar.git
cd GuardianStar
python3 deploy/verify.py
python3 -m hardware.guardian.integration_demo nav-context
python3 -m hardware.guardian.integration_demo visual-degraded
~~~

第一条 Python 命令逐项核对 [SHA-256](deploy/SHA256SUMS)，并把 q25、q35 的裸权重与原始 ZIP 内文件逐字节比较。通过后显示 `OK`。后两条输出示例 JSON，不会发送消息。若只下载单个包，执行 `sha256sum 文件名` 后与清单同一行比较。Windows 可用 `Get-FileHash -Algorithm SHA256 文件名`。校验失败时请重新取得同一提交中的配套文件。

<a id="demo"></a>
## 2. 先看管理后台

安装 .NET 10 SDK 后运行以下命令。

~~~bash
dotnet run --project software/GuardianStar.Admin -c Demo -p:DefineConstants=GUARDIAN_DEMO
~~~

打开 <http://127.0.0.1:5188/>。演示使用两台模拟设备，自动登录，重启后数据恢复。只供本机查看，不要把演示版暴露给外网。按 Ctrl+C 停止。仓库提供的两个服务 ZIP 均为 Release 构建，不含演示登录入口。

<a id="edge"></a>
## 3. 树莓派 5 和松果 CAM2

### 3.1 安装与台架启动

准备 Raspberry Pi OS 64 位、Python 3.11+、RabbitMQ、ALSA 和 espeak-ng。可直接使用克隆的仓库。若用精简部署包，将 `GuardianStar-Pi.tar.gz` 复制到树莓派用户主目录，按下列命令解压到一个空目录。精简包只包含设备运行文件、测试和 `check.py`，训练与云端程序保留在完整仓库中。

~~~bash
mkdir -p ~/guardianstar
tar -xzf ~/GuardianStar-Pi.tar.gz -C ~/guardianstar
cd ~/guardianstar
~~~

在所选项目目录继续。不要在同一个虚拟环境中混装设备与大模型依赖。

~~~bash
sudo apt update
sudo apt install -y python3-venv rabbitmq-server alsa-utils espeak-ng
sudo systemctl enable --now rabbitmq-server
sudo rabbitmq-diagnostics -q ping
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r hardware/guardian/requirements.txt
cp -n hardware/guardian/local.example.toml hardware/guardian/local.toml
chmod 600 hardware/guardian/local.toml
python -m unittest discover -s hardware/guardian/tests
python -m hardware.guardian
~~~

保持前台服务运行。另开终端，进入相同目录，运行 `.venv/bin/python check.py status`。应能看到 `HTTP OK` 和协议版本。无定位源时 `GPS False` 只表示当前没有有效位置。若端口被占用，先检查是否已部署 systemd 服务。

### 3.2 配置对照

| 文件 | 配置项和操作 |
| --- | --- |
| [Pi 公共配置](hardware/guardian/settings.toml) | `edge.device_id` 与云端一致。初始监听 `127.0.0.1:8090`，`cloud_url` 留空可先做本机测试。云端接入时填写 HTTPS 根地址。 |
| [Pi 私有配置模板](hardware/guardian/local.example.toml) | 复制为同目录 `local.toml`。`device_token` 对应 Cloud 的 `DeviceToken`。`cam_token` 单独随机生成，非回环监听至少 24 字符。公交及语音合成凭证按需填写。 |
| [CAM2 模板](hardware/guardian/cam.example.toml) | 在 CAM2 上复制为 `cam.local.toml`。`edge_url` 指向 Pi 在专用链路上的地址，`cam_token` 与 Pi 一致。只在受控网络使用明文 HTTP。 |
| [语音配置](hardware/voice/settings.toml) | 设备主服务读取 `hardware/voice/local.toml` 的 `[deepseek]` 段和 `api_key` 字段。文件应仅限运行用户读取。独立语音 CLI 另支持 `DEEPSEEK_API_KEY`。 |
| [应用与队列](hardware/voice/applications.toml) | 定义意图、队列、槽位、默认值和澄清问题。RabbitMQ 默认使用本机 5672，改动后需同步生产者与消费者。 |

在 `settings.toml` 内可选择 `audio.output = "alsa"` 做 Pi 本机播放测试，默认 `"cam"` 发往 CAM。`audio.vosk_model_dir` 指向已解压的 [Vosk 中文模型](https://alphacephei.com/vosk/models)。VoxCPM 服务、公交 GTFS 数据源、心率设备、短信或外呼 Webhook 需按实际环境提供，仓库不含第三方服务账号。

### 3.3 接线与 CAM2

1. 断电后按 [接线表](docs/interface_contract_v2_1.md) 确认物理脚号、BCM 编号、电源、共地和电平转换。GPS 串口归属、超声 Echo 回路等未确认项保持断开，按现场手册逐项验收。
2. 在 CAM2 上准备支持 Python 3.11、MaixPy 和播放工具的系统，复制部署包并解压。启用串口时安装 pyserial。Pi 端 `cam_uart.serial_device` 和 CAM2 端 `bridge_uart.serial_device` 按实机设备节点填写，默认波特率 115200。GPS 只在实际连接它的一端配置，默认 9600。
3. CAM2 需要 IP 通道才能传音频、画面和播报。把 Pi 的 `edge.listen_host` 改为专用链路地址，配置独立的共享令牌并重启。不要将 8090 直接暴露到公网。UART 用于短报文。
4. 在 CAM2 项目目录运行以下命令。复制模板后先编辑本机配置，再执行启动命令。

~~~bash
cp -n hardware/guardian/cam.example.toml hardware/guardian/cam.local.toml
chmod 600 hardware/guardian/cam.local.toml
# 填写 edge_url、cam_token 和已核实的设备名
python3 -m hardware.guardian.cam2_agent hardware/guardian/cam.local.toml
~~~

台架通过后，检查 [Pi 服务](hardware/guardian/deploy/guardian-edge.service) 和 [CAM2 服务](hardware/guardian/deploy/guardian-cam.service) 的用户、工作目录及解释器。Pi 模板默认使用 `guardian`、`/opt/guardianstar` 及其 `.venv`。确保该用户有串口、音频和状态目录权限。先停止同一实例的前台程序，然后在使用 systemd 的 Pi 执行以下命令。

~~~bash
sudo install -m 644 hardware/guardian/deploy/guardian-edge.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now guardian-edge
sudo journalctl -u guardian-edge -n 80 --no-pager
~~~

CAM2 仅在系统支持 systemd 时按同样方法使用 `guardian-cam.service`。完整操作与回退请见 [现场手册](docs/field-guide/GuardianStar-field.pdf)。独立的 [INMP441 录音方案](hardware/microphone.md) 属于另一种接入方式，当前 CAM2 方案无需同时安装它。

<a id="cloud"></a>
## 4. 云服务和独立管理站

### 4.1 使用发布包

服务器需要 ASP.NET Core 10 Runtime。用 `dotnet --list-runtimes` 确认存在 `Microsoft.AspNetCore.App 10.x`。两个 ZIP 包均为框架依赖发布，需要各自的工作目录。没有预置密码。下面示例只绑定回环地址，适合单机联调。

~~~bash
mkdir -p run/cloud run/admin run/data
python3 -m zipfile -e deploy/GuardianStar-Cloud.zip run/cloud
python3 -m zipfile -e deploy/GuardianStar-Admin.zip run/admin
chmod 700 run/data
~~~

在密码管理器中分别生成至少 32 字符的随机设备令牌、家属令牌和管理员密码。以下 `read -s` 提示不会回显。两个终端都从仓库根目录开始。在终端一启动 Cloud。

~~~bash
export DeviceId=guardian-01
read -rsp 'DeviceToken > ' DeviceToken && echo
read -rsp 'FamilyToken > ' FamilyToken && echo
export DeviceToken FamilyToken
export StatePath="$PWD/run/data/guardianstar.json"
cd run/cloud
dotnet GuardianStar.Cloud.dll --urls http://127.0.0.1:5080
~~~

在终端二先确认 `/health` 返回 `ok`，再启动管理站。第二次输入的家属令牌须与终端一相同。

~~~bash
curl -fsS http://127.0.0.1:5080/health
export Targets__0__Id=guardian-01
export Targets__0__Name=GuardianStar
export Targets__0__Url=http://127.0.0.1:5080
read -rsp 'FamilyToken > ' Targets__0__Token && echo
read -rsp 'AdminPassword > ' AdminPassword && echo
export Targets__0__Token AdminPassword
cd run/admin
dotnet GuardianStar.Admin.dll --urls http://127.0.0.1:5180
~~~

访问 <http://127.0.0.1:5180/>，用管理员密码登录。若有多台设备，每个 Cloud 实例对应一个设备，管理站可继续配置 `Targets__1__Id` 等。测试结束后停止进程并关闭临时终端。

| 变量 | 使用者和限制 |
| --- | --- |
| `DeviceId` | Cloud、Pi、管理站和手机保持一致。示例为 `guardian-01`。 |
| `DeviceToken` | Pi 的 `device_token` 及经授权的手机预案。不得与家属令牌共用，至少 24 字符。 |
| `FamilyToken` | 家属端与管理站 `Targets__0__Token`，至少 24 字符。 |
| `AdminPassword` | 管理员单独使用，至少 16 字符。不得使用令牌代替。 |
| `StatePath` | 云端 JSON 状态文件，默认 `state/guardianstar.json`。升级时应保留独立持久目录。 |
| `DeepSeekApiKey`、`AlertWebhook` | 可选云端语音网关和外部通知通道。Webhook 接收端应按 `Idempotency-Key` 去重。 |

正式部署应使用服务管理器和密钥托管，配置 TLS 证书与 HTTPS/WSS，参照 [Nginx 配置](software/GuardianStar.Cloud/nginx.conf.example)。管理站限管理员网络访问。手机和异机 Pi 不能使用服务器的 `127.0.0.1`。告警确认会改变设备端提醒状态，验收应使用测试设备。

### 4.2 从源码重建

需要 .NET 10 SDK。[Cloud](software/GuardianStar.Cloud) 和 [Admin](software/GuardianStar.Admin) 共用 [Contracts](software/GuardianStar.Contracts)。以下命令生成与发布包相同类型的输出，需保留整个输出目录，包括 Admin 的 `wwwroot`。

~~~bash
dotnet publish software/GuardianStar.Cloud -c Release -p:UseAppHost=false -p:DebugType=None -p:DebugSymbols=false -o run/cloud-new
dotnet publish software/GuardianStar.Admin -c Release -p:UseAppHost=false -p:DebugType=None -p:DebugSymbols=false -o run/admin-new
dotnet build software/GuardianStar.Cloud -c Release
dotnet build software/GuardianStar.Admin -c Release
python3 software/tests/admin_smoke.py
~~~

最后一条命令启动两个临时服务，使用随机凭证和独立状态，正常时显示 `Admin smoke test passed`。更多配置见 [部署文档](docs/deployment.md) 和 [后台文档](docs/admin.md)。

<a id="android"></a>
### 4.3 Android 家属端

[源码](software/GuardianStar.Family) 使用 .NET 10 for Android，最低 Android API 26。仓库保留 [原调试 APK](deploy/GuardianStar-Family-debug.apk)，未在真机验证，可能依赖开发机快速部署。建议用具备 Android SDK 和 JDK 的环境构建可独立安装的调试包。

~~~bash
dotnet workload install android
dotnet build software/GuardianStar.Family -c Debug -p:EmbedAssembliesIntoApk=true
find software/GuardianStar.Family/bin/Debug -iname '*-Signed.apk'
~~~

将列出的签名 APK 复制到测试手机，或用 `adb install -r` 后接文件路径。打开连接设置，填写 Cloud 的 HTTPS 地址、设备编号和家属令牌，按需授权通知和定位。手机求助预案另需设备令牌。正式发布请使用独立的正式签名和发布构建，勿上传签名私钥。

发布前请在干净的工作目录中一次完成 Release 构建。不要把单独执行 Compile 后的中间文件用于 APK 打包。v0.4 增量包曾丢失 MainActivity、扫码和告警服务的 JNI 入口，即使签名通过也无法启动。对当前双 ARM 架构的签名包执行以下检查，再在测试机上验证冷启动和保留绑定的覆盖升级。

~~~bash
python software/tests/check_family_apk.py "$APK"
~~~

<a id="model"></a>
## 5. 从训练权重运行中文路由

### 5.1 选择版本

| 版本 | 训练产物 | 运行入口 |
| --- | --- | --- |
| V1 · 0.5B | [LoRA 适配器和原始评估](hardware/edge_router/GuardianStar-0.5B-LoRA.zip) | [router.py](hardware/edge_router/router.py)，单轮意图分类 |
| V2 · 0.5B | [适配器和任务头](hardware/edge_router/v2/gs-v2.zip) | [V2 指南](hardware/edge_router/v2/README.md)，联合识别与校验 |
| V3 · q25 | [Qwen2.5-0.5B-Instruct 增量](hardware/edge_router/v3/weights/q25) | [network.py](hardware/edge_router/v3/network.py)，建议首先测试这一版 |
| V3 · q35 | [Qwen3.5-0.8B 增量](hardware/edge_router/v3/weights/q35) | 同一加载器，作为较大底座对照 |

**训练权重已经包含在仓库里。** V3 每个目录的 `trainable.safetensors` 保存最后一层的 LoRA 与任务头，`model.json` 保存底座版本、训练记录和阈值。须将两者配套使用。不能把增量单独当作完整语言模型或通用 PEFT 适配器加载。原始 [v3.zip](hardware/edge_router/v3/v3.zip) 还含逐条验证集和测试集输出。

第三方预训练底座由相应上游仓库提供，依照各自许可使用。预取脚本按以下修订下载，避免误用最新版。

| 标识 | 底座 | 修订 |
| --- | --- | --- |
| q25 | [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | `7ae557604adf67be50417f59c2c2f167def9a775` |
| q35 | [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) | `2fc06364715b967f1860aea9cf38778875588b17` |

### 5.2 首次联网准备与离线推理

在有足够内存和磁盘的开发机上先跑 q25。建议用 Python 3.11 或 3.12 独立环境。按机器的 CPU 或 CUDA 版本安装适配的 PyTorch 后再安装其余依赖。当前实现 CPU 采用 FP32，内存占用远大于增量文件体积。

~~~bash
python3 -m venv .venv-model
source .venv-model/bin/activate
cd hardware/edge_router/v3
python verify.py
python -m pip install -r requirements.txt
export HF_HOME="$PWD/.hf-cache"
python prefetch.py q25
HF_HUB_OFFLINE=1 python network.py weights/q25 "我想去市图书馆" "带我回家"
~~~

若需要较大底座，在同一环境和目录执行以下命令。

~~~bash
python prefetch.py q35
HF_HUB_OFFLINE=1 python network.py weights/q35 "我想去市图书馆" "带我回家"
~~~

离线迁移时将完整 `.hf-cache` 连同目录结构及符号链接一起复制，在目标机重新设置 `HF_HOME`。Python 包需与目标系统和 CPU 架构相匹配。不要跨架构复制虚拟环境。出现缓存缺失时，联网预取相同版本后再切回离线。Windows 使用 PowerShell 时可在 D 盘项目目录将 `$env:HF_HOME` 指向 D 盘的缓存目录，`$env:HF_HUB_OFFLINE = "1"` 只在预取完成后设置。

输出为 JSON 数组，每条带 `intent`、`slots`、`score` 和 `requires_review`。输入为单轮转写文本，每句 1 至 128 个字符，避免特殊标记。意图包含回家、目的地导航、公交查询、给联系人发消息、通话、陪聊、澄清和不支持。先处理 `CLARIFY` 和 `UNSUPPORTED`，其余候选还要检查否定、多意图、必填字段和用户确认。分数未校准，模型不得直接触发通话、发信或替代紧急通道。

<a id="research"></a>
### 5.3 复核和重训

仅复算存档结果不需要下载底座。在新的仓库副本根目录运行以下命令。部分脚本会重建结果文件，实验前请保留原件。

~~~bash
(cd hardware/edge_router && python3 verify.py && python3 replay.py)
(cd hardware/edge_router/v2 && python3 audit.py && python3 test_review.py && python3 review_replay.py)
(cd hardware/edge_router/v3 && python3 verify.py && python3 report.py && python3 audit.py)
~~~

- [V1 训练笔记本](hardware/edge_router/GuardianStar-Router.ipynb) · [V1 方法和限制](hardware/edge_router/README.md)
- [V2 联合训练](hardware/edge_router/v2/Joint-v2.ipynb) · [CPU 挑战集](hardware/edge_router/v2/Challenge.ipynb) · [V2 研究合包](hardware/edge_router/GuardianStar-0.5B-v2-research.zip)
- [V3 训练笔记本](hardware/edge_router/v3/Reproduce.ipynb) · [训练集](hardware/edge_router/v3/train.jsonl) · [验证集](hardware/edge_router/v3/dev.jsonl) · [测试集](hardware/edge_router/v3/test.jsonl) · [结果及限制](hardware/edge_router/v3/README.md)

重训可将对应笔记本上传到新的 Colab 会话，选择匹配的运行环境，按顺序执行。V3 也可在独立副本对应目录执行 `python fit.py q25` 或 `python fit.py q35`，会写入 `runs/`。V1、V2 和 V3 的依赖不同，不要混用。语料以合成中文指令为主，离线复核无法取代真实麦克风、方言和端侧负载实验。

## 6. 两组外部开发接口

| 模块 | 输入与回传 |
| --- | --- |
| 导航与转译 | 消费 `guardianstar.app.navigation` 的 `NAV_HOME` 或 `NAV_DESTINATION`，通过 `GET /v1/navigation/context` 获取上下文。按交接协议返回 `NAV_SPEAK` 等事件。 |
| 视觉定位与超声测距 | 按 [交接说明](docs/integration_handoff.md) 回传 `OBSTACLE_ALERT` 与 `VISUAL_STATUS`。Pi 提供 `POST /v1/obstacle` 和 `GET /v1/obstacles/status`。 |

使用直连交换机 `guardianstar.intents`，回传集成队列为 `guardianstar.app.device-integration`。已设置 CAM 令牌时，设备 HTTP 请求需带 `Authorization: Bearer <cam_token>`。以下默认只生成 JSON，末尾加 `--publish` 才会向台架 RabbitMQ 发送消息。`nav-context` 仅为 HTTP 样例。

~~~bash
python3 -m hardware.guardian.integration_demo nav-destination
python3 -m hardware.guardian.integration_demo nav-speak
python3 -m hardware.guardian.integration_demo obstacle
python3 -m hardware.guardian.integration_demo visual-degraded
~~~

## 7. 故障排查与升级

| 现象 | 优先检查 |
| --- | --- |
| Pi 启动失败或消息无法入队 | 检查虚拟环境、RabbitMQ 状态、5672 端口和连接地址。入队确认只表示消息被接收。 |
| CAM2 无响应或 401 | 检查 Pi 监听地址、防火墙、专用链路、双方令牌和串口节点。音频和图片不能只走 UART。 |
| 语音无输出 | 检查输入源、唤醒词、语音服务权限、播放设备和离线模型目录。独立语音 CLI 的 `--dry-run` 仍可能访问在线服务。 |
| 管理站无法连接或返回 404 | 检查 Cloud 的 `/health`、设备编号、家属令牌、TLS 和反向代理。勿将后台端口填作 Cloud 地址。 |
| 模型校验失败 | 先确认文件完整、分支一致、没有换行转换。再检查 q25 与 q35 的元数据和底座缓存是否配套。 |
| 手机启动即退出 | 用 `EmbedAssembliesIntoApk=true` 重建，检查架构、API 级别和签名，查看 `adb logcat`。 |

升级前记录 `git rev-parse HEAD`，停服务并备份 Pi 状态目录和配套的 `graph.key`、CAM2 未送达队列、Cloud 的 `StatePath` 与所有本机配置。使用受限的加密备份，不要提交这些文件。新版本解压到独立目录，校验后启动并复查健康接口。若失败，停新版本并恢复配套的旧程序、配置和状态快照。

## 8. 文档与排版源文件

[现场手册源码](docs/field-guide/field.typ) · [教程源码](docs/edge-tutorial/tutorial.typ) · [教程及实验包](docs/edge-tutorial/GuardianStar-V3.zip) · [论文源码](docs/edge-paper/article.typ) · [预印本合包](docs/GuardianStar-preprint.zip) · [字体许可证](docs/edge-paper/fonts/LICENSE)

已安装 Typst 时可从根目录重新生成 PDF。论文的图表与数据说明见 [排版说明](docs/edge-paper/README.md)。

~~~bash
(cd docs/field-guide && typst compile --ignore-system-fonts --font-path ../edge-paper/fonts field.typ GuardianStar-field.pdf)
(cd docs/edge-tutorial && typst compile --ignore-system-fonts --font-path ../edge-paper/fonts tutorial.typ tutorial.pdf)
(cd docs/edge-paper && typst compile --ignore-system-fonts --font-path fonts article.typ article.pdf)
~~~
