#set document(title:"GuardianStar 现场安装与逐线调试手册",author:"GuardianStar")
#set page(paper:"a4",margin:(x:22mm,top:22mm,bottom:22mm),header:[#text(9pt)[GUARDIANSTAR   /   FIELD GUIDE #h(1fr) 树莓派 5　·　松果 CAM2　·　接口 2.1] #v(3pt) #line(length:100%,stroke:.5pt)],footer:context [#line(length:100%,stroke:.4pt) #v(3pt) #text(9pt)[现场安装与逐线调试　·　2026 年 12 月 #h(1fr) #counter(page).display("1 / 1",both:true)]])
#set text(font:("Libertinus Serif","Noto Serif CJK SC"),lang:"zh",size:11.7pt)
#set par(justify:true,leading:7.8pt,spacing:10pt)
#set heading(numbering:"1")
#show heading.where(level:1):it=>block(below:12pt)[#text(size:18pt,weight:"bold")[#context counter(heading).display("1")　#it.body]]
#show heading.where(level:2):set heading(numbering:none)
#show heading.where(level:2):set text(size:12pt)
#show heading.where(level:2):set block(above:13pt,below:6pt)
#let sh(s)=block(width:100%,breakable:false,fill:luma(245),inset:7pt,above:6pt,below:6pt)[#set par(leading:4pt)
#text(font:("DejaVu Sans Mono","Noto Serif CJK SC"),size:9.7pt,raw(s,block:true))]
#let tab(cols,..c)=block(width:100%,above:9pt,below:9pt,breakable:false)[#set text(size:10.4pt)
#set par(leading:4pt)
#table(columns:cols,inset:6pt,stroke:none,table.hline(stroke:.8pt),..c.pos().slice(0,cols.len()).map(strong),table.hline(stroke:.45pt),..c.pos().slice(cols.len()),table.hline(stroke:.8pt))]
#let stop(body)=block(width:100%,stroke:.7pt,inset:8pt,above:9pt,below:9pt)[#body]
#let next=pagebreak
= GuardianStar 现场操作手册
#text(13pt)[树莓派 5 写卡、程序部署、断电接线与分模块验收]

*到场先做三件事。* 拍摄两块板正反面和排针方向，拔掉所有电源及可能反向供电的 USB 线，把 GPS 与超声波 ECHO 的信号线分别绝缘。先让裸板和软件通过，再逐个加模块。每改一项就记录结果，失败时退回上一项。

#stop[*两处接线不能按图直接上电。* GPS 的 TXD、RXD 疑似在图中相连，尚未确认独立接收端。超声波 ECHO 经转换器后的低压线疑似接地，图中未确认 Pi 输入脚。两处必须核对原理图网表和实物通断。不要先试接 18 脚，不要把 GPS 并到 8、10 脚。]

#tab((auto,1.5fr,2fr),[页],[阶段],[放行条件],[2–3],[备料、写系统、首次登录],[裸板可重启并通过 SSH 登录],[4–5],[复制程序、安装、启动],[测试通过，HTTP 与消息总线分别可用],[6–7],[排针定位、指南针],[断电逐线复核，三轴数据随转动变化],[8–9],[CAM2 联网、装程序、验音频],[鉴权通过，能录回听并收到 Pi 播报],[10–11],[启用 UART、回环、双板应答],[本地回环和跨板 ACK 均通过],[12],[GPS、超声波、温湿度],[只验证已批准的接线，未确认项挂起],[13–14],[语音、安全、开机启动],[离线与联网边界清楚，冷启动可恢复],[15–16],[排错、签收、关机],[每项有证据，测试状态隔离])
== 现场指令约定
“电脑”指操作人员电脑，“Pi”指树莓派的 Linux 终端，“CAM”指松果系统终端。命令框中不包含提示符。带反斜杠结尾的 Linux 命令需与下一行一起复制。示例采用全新设备、用户名 guardian、项目目录 /opt/guardianstar。已有设备先备份，不能覆盖原系统、密钥及状态库。

本手册对应随附的 GuardianStar-Pi.tar.gz。包内有端侧服务、CAM 桥接、配置模板、测试与 check.py。语音识别模型、个人密钥、导航和视觉测距实现均需另备。V3 训练权重尚未接入主服务。本文中的通过条件需现场实测，不能据此认定设备已可独立承担救援或避障。

== 一次只测一条链路
设备缺件时，只有 Pi 就能完成第 2–5 页。只有 Pi 与 CAM、没有接线确认时，可以先按第 8–9 页走私网，通过后再考虑串口。无法确认供电板规格时，使用各板认可的独立台架电源，不让未经确认的电池板参与首次启动。

#next()
= 开箱、检查与写入系统
== 2.1　清点工具
准备 Pi 5、散热器、可靠的 USB-C 电源（建议官方 27 W）、空白 microSD 卡（建议 32 GB 以上）、读卡器、网线、同网电脑、CAM2 及其配套电源、跳线和标签。带万用表、绝缘胶带、备用卡。首次启动最好带 micro-HDMI 线、显示器和键盘。检查电平脉冲另需示波器或适配电压的逻辑分析仪。

带走本 PDF 和同目录压缩包。提前准备能访问系统软件源和 Python 包源的网络。仅有压缩包无法离线安装全部依赖。若现场无网，出发前在目标 Pi 完成第 2–5 页并备好已验证的备用卡。

== 2.2　先判断是否需要重写
已有可登录系统时，在 Pi 运行下列命令。若为适配 Pi 5 的 Raspberry Pi OS、系统用户空间为 64 位、Python 至少为 3.11，可以保留系统直达第 3 页。生产卡先做整卡备份，优先拿空白卡调试。
#sh("cat /etc/os-release\ndpkg --print-architecture\npython3 --version")
== 2.3　电脑端使用 Raspberry Pi Imager
+ 先拔掉其他可移动硬盘，记下目标卡容量。把空白卡插进读卡器。使用已准备好的 Imager，项目文件保留在 D 盘。若工作电脑禁止使用系统盘缓存，直接在另一台已装 Imager 的 Linux 设备上写卡。
+ 设备选 Raspberry Pi 5。系统选 Raspberry Pi OS Lite（64-bit），需要桌面也可选 64 位桌面版。存储设备按容量、读卡器名称再次确认。写入会清空整张所选卡。
+ 在定制设置中把主机名设为 guardian-pi，用户设为 guardian，设置独立强密码或已掌握私钥的 SSH 公钥。开启 SSH。填好时区。首次优先有线，使用无线时填写当地国家或地区、SSID 和密码。
+ 开始写入，完整等待校验。校验失败换读卡器或卡重试。成功后安全弹出，忽略电脑对 Linux 分区的格式化提示。

#stop[*写系统和写程序是两步。* Imager 只写操作系统。第 4 页会把项目压缩包传入已启动的 Pi。不能把 tar.gz 当成系统镜像写到卡上。]

== 2.4　整理现场物品
将常用跳线按地、供电、信号分开，两端贴上来源与物理脚号。把未确认的 GPS RX、TX 和转换器低压输出单独收起。另备一台能创建隔离热点的设备。打印第 6 和第 16 页，分别放在接线台和记录台。

#next()
= 裸板首启与网络确认
== 3.1　上电顺序
+ Pi 断电时插入系统卡。安装散热器，检查无金属屑和悬空螺钉。此时 40 针排针保持空置，电池板不接。接网线，需要时接显示器和键盘，最后接 USB-C 电源。
+ 等待首次扩容与可能的自动重启。几分钟后看路由器客户端列表中的 guardian-pi，记下 IPv4。若有本机终端，用 hostname -I 查看地址。多个地址时取连接调试电脑的接口。
+ 电脑终端输入下列命令。若主机名无法解析，将 guardian-pi.local 换成记录的 IPv4。首次连接先核对主机指纹，确认是自己的设备才接受。输入密码时无字符回显属于正常现象。
#sh("ssh guardian@guardian-pi.local")
Pi 本地用以下命令核对主机指纹。更换系统卡后若出现密钥变更警告，先核对设备身份，不要关闭 SSH 校验。
#sh("ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub")
== 3.2　登录后逐项核验
#sh("whoami\ntr -d '\\000' < /proc/device-tree/model; echo\ndpkg --print-architecture\npython3 --version\nip -br addr\nip route\ntimedatectl status\ndf -h /\nvcgencmd get_throttled")
#tab((1fr,2.3fr),[检查点],[目标与异常处理],[账户和型号],[guardian、Raspberry Pi 5、arm64、Python ≥ 3.11。版本不符先解决系统兼容。],[网络和时间],[有局域网地址、默认路由和正确时间。无网先查网线、无线密码和访客网络隔离。时间错会导致 HTTPS、事件时效检查失败。],[供电和空间],[建议预留至少 5 GB。期望 throttled=0x0。非零先记录原值，排查欠压、散热以及历史状态，再冷启动复核。])
== 3.3　准备两个终端
电脑再开一扇窗口登录同一台 Pi。A 窗口运行主程序并保留日志，B 窗口发检查命令。每次重启都要重新连接，两边都要重新进入项目目录和虚拟环境。建议给 Pi 在路由器里保留固定地址。

#next()
= 把项目程序写入树莓派
== 4.1　电脑端传输
在电脑终端切到随附文件所在的 D 盘目录，以下两行以 PowerShell 为例。第二行把整个包放到 Pi 上 guardian 用户的主目录。使用其他电脑时，先切到实际存包的目录。
#sh("Set-Location -LiteralPath D:\\Projects\\GuardianStar\\docs\\field-guide\nscp GuardianStar-Pi.tar.gz guardian@guardian-pi.local:~/")
也可把压缩包复制到 U 盘，在 Pi 上用 lsblk -f 核对卷标和挂载点，复制到主目录。若 Lite 系统没有自动挂载，优先使用上述 scp 方式。无需复制整个仓库，也不要传开发电脑上的 local.toml。
== 4.2　Pi 端校验并解压
#sh("cd ~\nsha256sum GuardianStar-Pi.tar.gz\ntar -tzf GuardianStar-Pi.tar.gz | head")
本版 SHA-256 应逐字符相同。不同则重新复制，不能继续用损坏的包。
#sh("b10a98b87f000148ad877265fc678f5812da573a572c6bee4afc4515f1f95043")
#sh("ls -ld /opt/guardianstar")
若目录已存在，先停旧服务并按第 15 页备份，改用空目录或备用卡。下面只对全新安装执行。mkdir 若报已存在，停下，不要继续解压。
#sh("sudo mkdir /opt/guardianstar\nsudo chown guardian:guardian /opt/guardianstar\ncd /opt/guardianstar\ntar -xzf ~/GuardianStar-Pi.tar.gz\nls check.py hardware/guardian/__main__.py\nls hardware/guardian/settings.toml hardware/voice/applications.toml")
== 4.3　安装系统软件
#sh("sudo apt update\nsudo apt install -y python3-venv python3-pip rabbitmq-server \\\n  alsa-utils espeak-ng i2c-tools sqlite3 curl unzip psmisc\nsudo systemctl enable --now rabbitmq-server\nsudo rabbitmq-diagnostics -q ping")
期望最后一条显示 Ping succeeded 或成功返回。失败时看 sudo journalctl -u rabbitmq-server -n 50。软件源报域名错误先查 DNS，报证书时间错误先查时钟。不要把 5672 端口开放到公网。

== 4.4　选做，完成第 5 页后再返回此处
若需同机离线重装，可在联网且已完成第 5 页后，用同一 Pi 和同一 Python 版本预存可兼容的安装包。以下命令只处理 Python 依赖。系统软件与识别模型仍需提前安装。若下载失败，切勿把空目录当作离线环境。
#sh(".venv/bin/python -m pip wheel -w ~/gs-wheels -r hardware/guardian/requirements.txt\n# Offline install after creating the virtual environment\n.venv/bin/python -m pip install --no-index --find-links ~/gs-wheels \\\n  -r hardware/guardian/requirements.txt")

#next()
= 安装依赖并完成最小启动
== 5.1　Pi 终端 A
#sh("cd /opt/guardianstar\npython3 -m venv .venv\nsource .venv/bin/activate\npython -m pip install -r hardware/guardian/requirements.txt\npython -m pip check\npython -m unittest discover -s hardware/guardian/tests")
最后应为 OK，当前包包含 10 项程序测试。缺模块先执行 which python，确认路径包含 /opt/guardianstar/.venv。若找不到兼容轮子，记录包名、Python 版本和 arm64 架构，换用兼容的 64 位系统环境。不要用 sudo pip 修改系统环境。
== 5.2　隔离本次调试数据
#sh("cd /opt/guardianstar\ncp -n hardware/guardian/settings.toml hardware/guardian/settings.orig\nnano hardware/guardian/settings.toml")
在原有分组里修改对应行，保留其余字段，不要增加重复分组。首次仅将 edge 下的 state_dir 改为 "state-bench"。确认 cloud_url、gps 和 cam_uart 的 serial_device 都为空字符串，listen_host 为 "127.0.0.1"，compass.enabled 为 false，audio.output 为 "cam"。不要装入真实云端凭证。nano 用 Ctrl+O、回车保存，再用 Ctrl+X 退出。
#sh("python -m hardware.guardian")
看到“GuardianStar 已启动，设备接入端口 8090”后保留窗口。此时没有 CAM，不能期待声音。若有堆栈报错，先处理末行错误。
== 5.3　Pi 终端 B
#sh("cd /opt/guardianstar\nsource .venv/bin/activate\npython check.py status\nsudo rabbitmqctl list_queues name consumers\npython -m hardware.guardian.integration_demo visual-degraded --publish\npython check.py status")
第一遍应显示 HTTP OK 2.1、busy False。无外设时 GPS False、compass None 正常。队列 guardianstar.app.device-integration 应有消费者。投递模拟消息后稍等再查，visual 应为 DEGRADED 且有时间戳。此为模拟状态，不代表摄像头已工作。仅在隔离台架运行带 --publish 的命令。
#stop[*停机约定*　改配置前在 A 按 Ctrl+C。改接线前再执行 sudo poweroff，待关机完成，拔掉所有供电与 USB，确认无电。再次运行先执行本页 B 窗口前两行，再执行主程序。]

#next()
= 断电接线总图与核对表
先认板上的 1 脚标记或方形焊盘，必要时裸板上运行 pinout 对照后再关机。把实物转到 1 脚在左上，沿排针长边向下数。下图是从元件面看、只画前十排的编号示意。括号内为 BCM，排针号不随软件而变。
#align(center)[#set text(size:10pt)
#grid(columns:(151pt,30pt,30pt,151pt),align:(right+horizon,center+horizon,center+horizon,left+horizon),row-gutter:3pt,column-gutter:6pt,..{
let a=("3V3　指南针电源","SDA（2）","SCL（3）","DHT11 S（4）","GND　指南针","DRDY（17）","暂空","暂空","3V3　暂空","暂空")
let b=("5V　勿接信号","5V　勿接信号","GND　接 CAM","TX（14）→ U2R","RX（15）← U2T","暂空","GND　备用","TRIG（23）预留","未确认　留空","GND　备用")
let pin(i)=box(width:28pt,height:15pt,stroke:.6pt,fill:if i==1 {black} else {white})[#align(center+horizon,text(fill:if i==1 {white} else {black},str(i)))]
range(10).map(i=>(a.at(i),pin(i*2+1),pin(i*2+2),b.at(i))).flatten()
})]
#tab((1fr,1.7fr,1.65fr),[模块],[信号去向],[现场限制],[松果 CAM2],[左排母 U2R 接 8，U2T 接 10，GND 接 6],[两端独立合规供电。先确认 U2 电平与复用。],[QMC5883L],[1 接 VCC，9 接 GND，3 接 SDA，5 接 SCL，11 接 DRDY],[9 是本手册选用的等效地。仅限支持 3.3 V 的模块。],[DHT11],[7 接 S，负极接共地，正极按图取外部 3.3 V],[确认实物 S、+、− 丝印。不要把外部 3.3 V 并到 Pi 电源。],[超声波],[16 为 TRIG 预留。ECHO 经转换后目的脚待定],[未完成第 12 页核对前，整组保持断开。],[ATGM332D],[电源、地和独立串口按模块版本核验],[无独立接收端时先不供电、不接信号。])
#stop[*每次加线都重复*　断开所有电源，确认零电压，才可用通断档检查。先接共地，再接信号，最后接已确认的供电线。用电压档测量时黑表笔接参考地，红表笔只碰目标点。Pi GPIO 只按 3.3 V 逻辑使用。禁止短接 3.3 V、5 V 和地，禁止同时从排针与 USB-C 给 Pi 供电。]

== 台架供电检查
先把电池供电板与 Pi、CAM 全部分离，查明板型、极性、保护和额定输出。只由熟悉该供电板的人员按厂家说明单独上电，使用直流电压档核验标记的 5 V 与 3.3 V 输出。测完断电。若输出不稳、地脚不明或压降未验证，本次继续用独立电源，不凭“左地右电”猜针号。

#next()
= 第一块外设　指南针 I²C
== 7.1　先开接口，再断电接模块
Pi 先不接指南针。在终端执行以下命令，进入 Interface Options，选 I2C，选择启用并退出。按提示重启。若命令缺失，在 Raspberry Pi OS 上先安装 raspi-config。
#sh("sudo raspi-config\nsudo usermod -aG i2c,dialout,audio guardian\nsudo reboot")
重新登录后执行以下检查。应看到 i2c-1 设备和用户组 i2c。没有设备先检查接口开关和系统镜像。
#sh("id\nls -l /dev/i2c-1\npinctrl get 2-3\nsudo poweroff")
关机完成再拔电。确认模块为 QMC5883L，支持 3.3 V 供电和逻辑电平。按第 6 页接四条基本线。DRDY 为可选第五条线，软件轮询不依赖它。若模块带 5 V 上拉或型号不明，先隔离。复核无短路，再给 Pi 上电。
== 7.2　先看地址，再看连续数据
仅在本台架已确认只接这一块 I²C 模块时执行定点探测。先停应用，避免同时访问。
#sh("i2cdetect -y 1 0x0d 0x0d")
0d 表示地址有设备应答，不能单靠地址证明型号。双短横线表示无应答。先断电复查 3、5 脚是否接反，再查共地和供电。UU 表示被驱动占用，查清驱动，不要强制访问。出现其他型号时不要只改地址套用寄存器。
#sh("cd /opt/guardianstar\nsource .venv/bin/activate\nnano hardware/guardian/settings.toml")
在已有的 [compass] 分组中设置 enabled = true，保留 bus = 1、address = 0x0d。终端 A 重启主程序。终端 B 在项目目录执行
#sh("watch -n 1 .venv/bin/python check.py status")
缓慢转动板子，观察 compass 中 x、y、z 与 timestamp_ms。应有连续更新，转动时至少部分轴有明显变化。超过 3 秒无新数据会返回 None。按 Ctrl+C 退出观察。原始磁场还需安装方向、硬铁和软铁校准，不得直接当作北向角。

#next()
= CAM2 准备与私网鉴权
== 8.1　确认能在松果设备执行程序
先用松果固件支持的终端或 SSH 登录。账户、设备地址与 U2 设备名由实机确定，不猜默认密码。确认其为支持 Python 3.11 及以上、MaixPy 和板载 IMU 的 Linux 固件。在 CAM 上执行
#sh("python3 --version\npython3 -c 'import tomllib,maix; from maix.ext_dev import imu'\ncommand -v aplay\nip -br addr\ndate -u")
若缺 maix 或 imu，改用对应板型的厂商固件与自带解释器。缺 aplay 需在固件中补齐 ALSA 播放工具。若系统无可用终端或不支持这些依赖，先保留 Pi 单机验收，CAM 项登记阻塞原因。
== 8.2　先只接 IP，串口线仍拔下
两板接入同一隔离私网，关闭无线客户端隔离，或用已经验证的 USB 网络。两端 date -u 应一致。记录 Pi 在该网的地址。示例 192.168.50.20 仅供替换。不要使用公网、共享访客网或端口转发。当前示例使用明文 HTTP，只可传合成内容或无隐私的台架语音。
== 8.3　Pi 生成一次共享凭证
先在 Pi 终端 A 停主程序，在项目根目录操作。下列命令只为全新安装生成凭证。若提示文件已存在，保留原值，勿重复覆盖。
#sh("cd /opt/guardianstar\numask 077\npython3 - <<'PY'\nfrom pathlib import Path\nimport secrets\np = Path('hardware/guardian/local.toml')\nwith p.open('x') as f:\n    print('cam_token = \"' + secrets.token_hex(24) + '\"', file=f)\nPY\nnano hardware/guardian/settings.toml")
将 [edge] 下 listen_host 改为 Pi 私网地址，端口仍为 8090。确认 [audio] 的 output = "cam"。在私密终端用 nano 查看 local.toml，只把 cam_token 值交给同一台架的 CAM，不截屏、不写入手册。运行 .venv/bin/python -m hardware.guardian。
#sh("ss -ltn | grep 8090\ncurl -i http://192.168.50.20:8090/v1/navigation/context")
终端 B 无凭证请求应返回 401，再用 .venv/bin/python check.py status 应成功。拒绝连接先查绑定 IP，超时查私网路由、防火墙。非回环监听要求令牌至少 24 字符。

== 配置核对示例
以下是 Pi 设置文件中需要核对的行。它们位于已有的不同分组，切勿把整个文件替换为这几行。重新打开文件时，字符串必须带英文半角双引号。
#sh("[edge]\nlisten_host = \"192.168.50.20\"\nlisten_port = 8090\nstate_dir = \"state-bench\"\ncloud_url = \"\"")

#next()
= 安装 CAM 桥接并分段验音
== 9.1　把同一份包复制到 CAM
若固件支持 SSH，在电脑存包目录执行下列示例。将 user 和地址替换为松果实际账户与 IP。也可使用固件的文件管理器上传到该账户主目录。
#sh("scp GuardianStar-Pi.tar.gz user@192.168.50.21:~/")
在 CAM 终端进入新建的空目录。以下选用可写主目录，若目录已存在先换新目录。用第 4 页摘要核对压缩包。确认与 Pi 是同一份文件。
#sh("cd ~\nsha256sum GuardianStar-Pi.tar.gz\nmkdir gs-bench && cd gs-bench\ntar -xzf ~/GuardianStar-Pi.tar.gz\numask 077\ncp -n hardware/guardian/cam.example.toml hardware/guardian/cam.local.toml\nvi hardware/guardian/cam.local.toml")
vi 中按 i 编辑，Esc 后输入 :wq 并回车保存。将顶端 edge_url 改为 "http://192.168.50.20:8090"，cam_token 填入第 8 页同一串值。state_dir 用 "cam-bench"。保留 use_builtin_mic = true，own_camera 和 scene_updates 均为 false。先让两个 serial_device 都为空。
== 9.2　CAM 前台单步验证
#sh("python3 -c 'import hardware.guardian.cam2_agent'\npython3 check.py cam\npython3 check.py mic\naplay -q bench.wav\npython3 check.py wav")
执行 mic 后立即用正常音量说“守护星”，约三秒。应生成约 96,000 字节 PCM，回放应能听清。不要对着扬声器录音。wav 命令会把这段录音发给已配置的 Pi。空识别配置下返回 audio status offline 也表示请求已到达。若采样无声，先关闭其他录音程序并查板载设备和固件。
== 9.3　启动桥接并测反向播报
#sh("python3 -m hardware.guardian.cam2_agent hardware/guardian/cam.local.toml")
保持 CAM 与 Pi 主程序运行。立即在 Pi 的 B 窗口从项目目录执行下列指令。应听到“走过前面的红绿灯，在药店门口向左拐”。这是模拟播报，务必坐在台架前测试。
#sh(".venv/bin/python -m hardware.guardian.integration_demo nav-speak --publish")
样例约 5 秒过期。无声时查消息消费者、Pi 的 espeak-ng、CAM 的 aplay 和网络。桥接运行中不要再开第二个录音进程。测试结束停桥接后，可删除自录的 bench.wav。

#next()
= 树莓派 5 串口与本机回环
== 10.1　确认串口属于哪一组针脚
Pi 5 默认主串口可能通往独立调试插座。不要把 /dev/serial0 直接当作 40 针排针的 8 和 10。先停 Pi 主服务和 CAM 桥接，串口外设保持断开。确保 SSH 或显示器可用，以下操作会关闭串口登录。
#sh("sudo raspi-config")
在 Interface Options → Serial Port 中，登录 shell 选 No，串口硬件选 Yes。退出。检查系统配置文件和板载的 overlay 说明。已有同名条目不要重复添加。
#sh("dtoverlay -h uart0-pi5\ncd /boot/firmware\nsudo cp -n config.txt config.txt.gs-before\nsudo cp -n cmdline.txt cmdline.txt.gs-before\ngrep -nE 'uart|^\\[all\\]' config.txt\nsudo nano config.txt")
确认本机支持 uart0-pi5 后，在生效的 [all] 段中保留一条 dtoverlay=uart0-pi5。若已启用其他串口映射，先按固件说明消除冲突。保存重启。若系统没有上述文件或 overlay，先核对镜像，不要另建一个无效启动文件。
#sh("sudo reboot")
重新登录后执行。下面 ttyAMA0 是候选，实际检查须用本机映射。14、15 应分别显示 TXD0 和 RXD0 或等效复用名。确认没有 console=serial0 或相关 tty 的控制台参数，也没有 getty 或其他进程占用所选节点。
#sh("pinctrl get 14-15\nls -l /dev/serial* /dev/ttyAMA*\ncat /proc/cmdline\nsudo fuser -v /dev/ttyAMA0\nsystemctl status serial-getty@ttyAMA0.service --no-pager")
== 10.2　仅当复用、方向和节点均核实后做回环
Pi 关机拔电，确认没有 CAM、GPS 接在这对脚。只用一根短跳线连接物理 8 和 10。再次上电，确保没有主服务抢占串口。运行
#sh("cd /opt/guardianstar\n.venv/bin/python check.py loop /dev/ttyAMA0")
见 LOOP OK 才算本端收发通过。无回显复查设备路径、权限、复用和跳线。*再次关机、拔电、拆掉回环线，才可连接 CAM。*

#next()
= 跨板 UART 与双向确认
== 11.1　先识别松果 U2
查看实际固件的引脚复用表，确认左排母 U2T 和 U2R 已映射到可用的 UART2，且没有被调试控制台占用。若需要厂商工具开复用，先按该版本手册操作。设备名后缀不一定等于 UART 编号。CAM 终端检查
#sh("ls -l /dev/ttyS* /dev/ttyUSB* /dev/ttyAMA*\npython3 -c 'import serial; print(serial.VERSION)'")
缺少 serial 时，在固件允许安装且能导入 maix 的同一个解释器里安装 pyserial 3.5。已有只读固件则使用厂商支持的安装方式。未确认 U2 路径时，继续使用第 9 页的纯 IP 模式。
== 11.2　确认逻辑电平再交叉接线
先让两端信号分离，分别核对厂商规格与空闲 TX 对本板地的电压，必要时用示波器查看电平。两端都应明确兼容 3.3 V TTL。若为 1.8 V、5 V 或 RS-232，先停接，按实际方向选适配器。确认后两板关机断电。
#tab((1.5fr,auto,1.5fr),[树莓派 5 物理脚],[方向],[松果 CAM2 左排母],[6　GND],[共地],[GND],[8　BCM14 TX],[→],[U2R　接收],[10　BCM15 RX],[←],[U2T　发送])
不接两板之间的 5 V、3V3 供电线。通断档确认每条线通向正确端，TX 与 TX 没有误接。恢复两端供电。Pi 的 settings.toml 在 [cam_uart] 下填已验证的 serial_device，baud_rate = 115200。GPS 留空。运行 Pi 主程序。
== 11.3　不用 IP 兜底的独立串口测试
CAM 桥接先保持关闭。在 CAM 项目根目录执行，替换末尾路径。测试帧只上报模拟的视觉降级状态。两端采用 115200、8 位数据、无校验、1 位停止位。
#sh("cd ~/gs-bench\npython3 check.py uart /dev/REPLACE_WITH_U2")
必须显示 UART ACK OK。在 Pi 上运行 check.py status，检查 visual 时间戳是否更新。超时查共地、TX/RX、两端波特率及进程占用。若返回拒绝，核对包版本与时钟。普通桥接可能回退到 HTTP，不能替代本项。
通过后在 CAM 的 cam.local.toml 原 [bridge_uart] 中填相同 U2 路径和速率，重启第 9 页桥接。保留 IP 链路，串口不负责录音、图片和播报文件。

#next()
= 待确认接线与外部分工验收
== 12.1　GPS 先查网表，再接收数据
+ 断开电源并拔掉模块和两端线束。由硬件负责人在原理图软件中高亮 TXD、RXD 两条网络，再在独立线束上逐端测通断。若两线连在一起，先修线。拍照写下真正的接收板、RX 脚和端口路径。
+ 推荐先做单向接收。经负责人批准，可用独立、支持 3.3 V 逻辑的 USB 转 TTL 串口接 Pi。核对 ATGM332D 实物板供电和 TX 电平，GPS TXD 接适配器 RX，GND 共地。GPS RXD、PPS 和适配器 VCC 暂时分别绝缘。GPS 按其板卡规格单独供电，禁止重复供电。
+ 插入前后对照 ls /dev/serial/by-id/。停止正在读该端口的服务，拿到能看见天空的固定地点。将下列示例路径改为确认的端口，波特率从模块资料确认，项目默认候选为 9600。
#sh("cd /opt/guardianstar\n.venv/bin/python check.py gps /dev/ttyUSB0 9600")
每次检查约 30 秒。GPS FIX OK 表示收到校验通过并可解析的有效 RMC 或 GGA。NO FIX 且行数为零，查接收线、波特率和供电。有行数但无定位，检查天线、视野、语句类型与定位有效标志，冷启动可等待数分钟再试。不要上报虚构位置。将已验证路径填入实际接收板的 [gps]，仅启用一端。重启后 Pi 查询状态，期望 GPS True，超过 30 秒未刷新需查源数据。
== 12.2　HC-SR04 与 DHT11 的停接边界
#stop[*普通 HC-SR04 的 ECHO 可能输出 5 V，禁止直连 Pi。* 图中 RXI2、RXO2 的丝印不能单独证明方向。先查转换器型号和方向，再核实低压输出是否误接地。没有网表、实测电平或明确的 Pi 输入脚时，不接 ECHO，不运行测距。]
由硬件负责人先在 Pi 输入断开的独立台架核实供电板 5 V、3.3 V、公共地与转换器 HV、LV。用合适的脉冲源和示波器检查低压侧幅度、脉宽和过冲。普通万用表读数不能证明脉冲峰值安全。确认后断电，按签字后的网表接线。TRIG 预留 16 脚，ECHO 的 BCM 号由避障组确认后写入其配置。

DHT11 的 S 预留 7 脚，确认信号上拉只到 3.3 V 且未启用占用 BCM4 的单总线功能。温湿度读数、距离校准、视觉定位与导航 API 由对应模块负责人单测。主服务不会自动启动这些算法。先对静止物体做台架测试，不让人靠近真实车流或台阶验证。

#next()
= 语音、定位上下文与模拟告警
== 13.1　先验证本地语音链路
Pi 可先检查本地合成是否能生成文件。此处只写入测试 WAV，不要求 Pi 自带扬声器。
#sh("cd /opt/guardianstar\nespeak-ng -v cmn -w bench-tts.wav '守护星'\nls -lh bench-tts.wav")
如需断网唤醒，提前从末页官方模型列表取得兼容的 Vosk 中文模型。将解压后直接包含 am、conf 等目录的模型根目录复制到 Pi，例如 /opt/guardianstar/models/cn。检查 guardian 用户有读权限。不能把 ZIP 或多套一层的父目录填入。
#sh("ls models/cn/am models/cn/conf\nnano hardware/guardian/settings.toml")
在 [audio] 设 vosk_model_dir = "/opt/guardianstar/models/cn"，wake_phrase 保留“守护星”。重启主服务，CAM 停桥接，重复第 9 页 mic 和 wav。说“守护星”后期望 offline_awake。然后启动桥接，安静环境再说一次并停顿，应听到回应。无反应先查本地回放、模型是否支持所用词表，再检查 CAM 的 mic_rms_gate。默认 350，过高漏录、过低误触，每次只改一项。只接 UART 无法传 WAV。
== 13.2　区分本地、联网与交接接口
在线语音是可选项。程序从 hardware/voice/local.toml 的 [deepseek] 读取 api_key。只用单独授权的有效凭证并将文件权限设为 600。先核实该账户支持代码里的语音转写接口 /v1/tools/asr 及配置的文本模型。不支持时可回退离线路径，听到播报不能证明在线识别成功。仅在获准后使用非隐私测试语音。V3 权重不放入该配置。
#sh(".venv/bin/python -m hardware.guardian.integration_demo nav-context\n.venv/bin/python -m hardware.guardian.integration_demo obstacle")
上述两条只打印样例。实际定位状态取自 check.py status。导航组读取 /v1/navigation/context，避障组向 /v1/obstacle 提交约定报文，均带 Bearer 鉴权。接口可达与算法完成分别记录。
== 13.3　仅在完全隔离的演示设备上验证 SOS
确认 Pi 无云地址、无设备令牌，CAM 只指向台架 Pi，双方使用专用测试状态目录，无真实通知接收者。不能满足就跳过。先完成第 14 页冷启动验证，再做本项。提醒周围人员，保持板子静止，按住已核实的 CAM SOS 键约 2 秒。期望收到求救播报。若无响应，查键码（模板 352）、桥接、消息和扬声器。
#sh("sqlite3 -readonly hardware/guardian/state-bench/device.sqlite3 \\\n  'SELECT count(*) FROM active_alerts;'")
记录前后变化。离线告警会重播，停止进程只会暂停，重启仍可能恢复。按第 14 页隔离两端测试库，严禁直接把带模拟警情的设备改接正式云端。不要让人真实摔倒。

#next()
= 开机启动、重启复验与切换
== 14.1　先确认前台已通过
Pi 终端 A 按 Ctrl+C。确认账号为 guardian，工作目录和解释器均与模板一致。若使用其他用户或目录，安装前修改服务的 User、WorkingDirectory、ExecStart 三处。已有同名服务先备份和审阅，以下仅适用于新装。
#sh("cd /opt/guardianstar\ncat hardware/guardian/deploy/guardian-edge.service\nsudo install -m 644 hardware/guardian/deploy/guardian-edge.service \\\n  /etc/systemd/system/guardian-edge.service\nsudo systemctl daemon-reload\nsudo systemctl enable --now guardian-edge\nsystemctl is-active guardian-edge\nsudo journalctl -u guardian-edge -n 40 --no-pager\n.venv/bin/python check.py status")
应为 active，并且 HTTP 可用。若绑定私网 IP，开机时网络可能晚于服务，等网络就绪后再检查重启次数。日志出现地址不可用时核对 DHCP 保留地址。不要同时在终端启动另一个实例。
== 14.2　CAM2 常驻
若 CAM 有 systemd，先核对 pwd、whoami、command -v python3。查看 hardware/guardian/deploy/guardian-cam.service。模板默认 /opt/guardianstar 和 /usr/bin/python3。第 9 页使用主目录，必须改成 pwd 实际显示的绝对路径和可导入 maix 的解释器。用有设备权限的账户设置 User。在 CAM 的 gs-bench 目录里先用 vi 修改 hardware/guardian/deploy/guardian-cam.service。停前台后执行
#sh("sudo cp hardware/guardian/deploy/guardian-cam.service /etc/systemd/system/\nsudo systemctl daemon-reload\nsudo systemctl enable --now guardian-cam\nsudo journalctl -u guardian-cam -n 30 --no-pager")
若无 systemd 或 sudo，使用固件支持的启动管理器设置同一工作目录和第 9 页的桥接命令，或保留前台运行并登记未常驻。不要在 Pi 上启动 CAM 服务。
== 14.3　断网与冷启动
受控断开外网但保留局域网，复查本地录音、模拟播报。再正常关机，断电重启两板，不开前台，检查服务、HTTP、轴读数、CAM 播放。记录是否自动恢复。已启用服务时，手动探测某个串口前必须先停占用方。
== 14.4　模拟告警善后
停止两个服务并保持云端禁用。分别保留 Pi 的 state-bench 和 CAM 的 cam-bench 目录，用全新的隔离目录名重启复验。确认两端均无测试待发事件、无重播、busy 为 False，才可交由部署方配置正式 HTTPS 地址和设备凭证。不能通过删除或改名真实告警库来消警。现场仍在使用的设备须走实际响应流程。

== 常用停启命令
在 Pi 上执行第一组，CAM 仅在已安装对应 systemd 服务时执行第二组。停止后如要改线，仍须正常关机并拔电。仅改配置时可用 restart。
#sh("sudo systemctl stop guardian-edge\n# On CAM only\nsudo systemctl stop guardian-cam")

#next()
= 现场故障排查与回退
#tab((1.1fr,2.6fr),[现象],[按顺序检查，修复后回原步骤复测],[无显示、不断重启],[拔电，去掉外设与电池板，用独立可靠 USB-C 电源和已校验的备用卡。检查散热、卡座和供电告警。发现异常发热、异味立即停电。],[SSH 连接超时],[本机看 ip -br addr。先确认电脑与 Pi 在同网，再查 ssh 服务、访客隔离、路由和地址变化。密钥不符先核实主机。],[找不到 hardware],[执行 pwd，应在 /opt/guardianstar。确认项目没有多套一层目录，用 .venv/bin/python -m hardware.guardian。],[端口 8090 已占用],[执行 sudo ss -ltnp，找出进程。已作为服务启动时不要再次跑前台。不要直接结束未知进程。],[HTTP 401 或 404],[401 查 cam_token 是否一致，含大小写和空格。404 核对 /v1/navigation/context 等路径和请求方法。不要把令牌写进网址。],[总线重连或无播报],[先 ping RabbitMQ、查队列消费者，再确认样例未过期、CAM 轮询正常、aplay 不被占用。模拟状态成功不代表音频可用。],[CAM 录音失败],[停掉其他采集程序，检查 MaixPy 版本和录音权限。先做本地录音回放，再测 HTTP。CAM 与 Pi 要使用不同的解释器。],[串口无 ACK],[确认已拆回环线，核对 U2 复用、TX 与 RX 交叉、共地、115200 和两端设备节点。检查系统控制台。只允许断电改线。],[指南针空值],[核对 i2c-1、地址、芯片型号、用户组和日志。附近电机与磁铁会干扰方位。],[GPS 空值],[查 332D 是否真正接到独立 RX、是否有效定位、样本是否过期。不把航向角当静止时的朝向。])
== 15.1　保存日志与配置
Pi 若已装服务，先在项目根目录操作。日志和配置可能含敏感信息，保存在授权设备内，分享前脱敏。前台模式先用 Ctrl+C 停止。备份前确认剩余空间。
#sh("cd /opt/guardianstar\numask 077\nsudo journalctl -u guardian-edge -n 150 --no-pager > ~/gs-edge.log\nsudo systemctl stop guardian-edge\nout=\"$HOME/gs-backup-$(date +%Y%m%d-%H%M%S).tar.gz\"\ntar -czf \"$out\" hardware\ntar -tzf \"$out\" | head")
== 15.2　只回退出错的改动
改错配置时先备份当前文件，再用 nano 恢复上一次确认的值。启动项改坏时先对照第 10 页备份与当前文件，只撤销本次新增的冲突行。临时禁用串口可将两端对应 serial_device 置空，回到已验证的私网模式。恢复后重新查日志和状态。

#next()
= 现场验收记录与关机
#set text(size:10.5pt)
#set par(leading:5pt,spacing:6pt)
#let tab(cols,..c)=block(width:100%,above:6pt,below:6pt,breakable:false)[#set text(size:9.8pt)
#table(columns:cols,inset:(x:4pt,y:7pt),stroke:.35pt,..c.pos())]
#table(columns:(1fr,1fr,1fr),stroke:.4pt,inset:6pt,[日期与时间 #v(12pt)],[操作人],[复核人],[Pi 编号 #v(12pt)],[Pi 地址],[CAM 地址],[Pi 串口 #v(12pt)],[CAM U2],[GPS RX])
每行填“通过 / 失败 / 未接 / 待复核”，写下可复现的证据。不要在表上填写密钥、家庭地址或真实联系人。模拟通过和实物通过分别签字。
#tab((1.4fr,1.35fr,.8fr,1fr),[项目],[最小证据],[结论],[备注或日志],[裸板与供电],[型号、arm64、无欠压],[],[],[写入与依赖],[摘要一致、测试 OK],[],[],[Pi 主程序],[HTTP OK 2.1],[],[],[RabbitMQ],[消费者与时间戳更新],[],[],[指南针],[地址、转动三轴变化],[],[],[CAM 私网],[无令牌拒绝、有令牌成功],[],[],[麦克风与扬声器],[回听与下行播报分开测],[],[],[UART 两端],[LOOP OK、UART ACK OK],[],[],[GPS],[独立接收、有效定位],[],[],[超声波与 DHT11],[电平记录、负责人复核],[],[],[离线语音],[实际唤醒与播报],[],[],[隔离 SOS],[键码、入库、善后复核],[],[],[冷启动与网络恢复],[无需手动拉起],[],[],[导航及避障交接],[注明模拟或实机],[],[])
== 离场前
保存接线照片和实测电压，给未接线端贴标签并绝缘。确认未遗留模拟告警或真实凭证副本。先停止现场测试，按 CAM 固件要求关机，Pi 执行 sudo poweroff，确认两端系统停止后再断电、收线、取卡。若留机运行，登记值守人、故障联系办法和未验收项。
== 依据与查阅入口
#text(size:9.6pt)[项目依据为 docs/interface_contract_v2_1.md、docs/deployment.md、docs/integration_handoff.md 和本次程序包。点击查阅 #link("https://www.raspberrypi.com/documentation/computers/getting-started.html")[官方写卡说明]、#link("https://www.raspberrypi.com/products/raspberry-pi-5/")[Pi 5 供电与接口]、#link("https://www.raspberrypi.com/documentation/computers/configuration.html#primary-and-secondary-uarts")[串口配置]、#link("https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README")[UART overlay]、#link("https://learn.adafruit.com/distance-measurement-ultrasound-hcsr04/connect-the-sensor")[ECHO 降压说明]、#link("https://alphacephei.com/vosk/models")[Vosk 模型列表]。]
