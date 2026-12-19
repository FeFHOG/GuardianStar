# 守护星 CareStar · 松果CAM (MaixCAM2) 首页与导航

面向老人的出行陪伴终端应用，运行在松果 CAM（MaixCAM2，640×480 触摸屏）上：
首页信息 + 语音/预设地点检索 + 步行与公共交通（公交/地铁）导航 + 公交站台信息页。

基于 MaixPy 4.12.6 与 maix_lvgl（LVGL 9.1）实现，界面按 `UI/main.mxgp`（1200×900）等比缩放到 640×480。

## 功能

- **首页**：实时时间、农历日期、天气（Open-Meteo，离线回退示例值）；右侧地点卡片轮播（菜市场 / 公园 / 天安门广场 / 医院，对应 `resource/` 图片，可滑动、点选、自动轮播）；左下角双环 +「今天想去哪儿？」。
- **长按「今天想去哪儿？」3 秒**：进入语音聆听（「正在聆听」），松手后立即改为「请稍候」→ `MiniCPM-o-4.5-Realtime` 实时转写 → `MiniCPM-V-4.7-35B-A3B` 提取地点 → 高德地图地点检索 → 橙色「已为您查找到 N 个地点」→ 2 秒后地点列表 → 点选或 5 秒默认第一个进入导航。
- **长按右侧地点卡片 3 秒**：以该卡片地点名为关键词直接查高德（同样进入地点列表 / 导航）。
- **步行 + 公共交通导航**：高德公交路线规划（`direction/transit/integrated`，无公交方案回退步行）解析为步行段与乘车段：
  - 全屏摄像头实时画面作背景；
  - 左上角指示：转向箭头 + 大字（稍向右转 / 向右转 / 直行 / 请掉头）+ 距离与「前方左转/右转」；
  - 右上角**闪光灯开关按钮**（启用摄像头时可用，点击开/关补光灯）；
  - 底部白底黑刻度指南针条：15° 一刻度、30° 整数倍朝上（北/东/南/西 或角度），其余朝下交替，边界裁剪；黄色竖线标出目标方向；朝向对齐 ±5° 时中间刻度变绿；
  - 板载无磁力计，朝向由摄像头光流估算 + **整屏左右滑动**（滑动 1px ≈ 0.45°）手动调整；
  - **长按屏幕约 1.2 秒跳过当前路段**（演示用）：直行 → 转弯 → 乘公交/地铁 → 下车步行……；最后一段到达后长按返回首页。
- **地铁 / 公交乘车页**：进入乘车段时自动关闭摄像头与闪光灯，全屏居中大字显示（适老化）：顶部「请乘坐地铁 / 请乘坐公交」、线路主题色色块 + 线路名（青岛地铁按线路配色，公交绿色）、「开往 XX」、上车站、乘坐站数与下车站；长按屏幕可跳过本段。
- **语音播报（板载 TTS）**：使用板载 MeloTTS（`/root/models/melotts/melotts-zh.mud`）与 `audio.Player`，嵌入回复与导航：地点查找结果、地点列表提示、步行转向与距离、乘车段（线路 / 方向 / 上下车站 / 站数）、到达目的地、到达公交站台等均会语音播报。
- **公交站台信息页**：导航中 GPS 位置 40 米内有公交站时自动弹出（站名、距离、经过线路、开往方向、参考到站时间），长按屏幕继续。
- **GPS**：UART2（B0/B1，9600 波特）读取 NMEA（RMC/GGA）；无定位时默认锁定在青岛市纺织谷（36.145627, 120.377233），地点检索也带 `city=青岛`。

## 目录

```
carestar/
├── app.yaml            # MaixPy 应用信息
├── main.py             # 全部逻辑（首页 / 语音 / 地点检索 / 导航 / 公交页）
├── icon.png            # 应用图标
├── api_key.txt         # (本地，不入库) ModelBest API Key
├── amap_key.txt        # (本地，不入库) 高德 JS API Key + 安全密钥，各一行
├── api_key.example.txt
├── amap_key.example.txt
└── assets/             # RGB565 原始位图（卡片、双环、箭头、公交/地铁图标）
```

## 板端部署

1. 把整个 `carestar/` 目录放到 `/maixapp/apps/carestar/`。
2. 板端安装 LVGL 绑定（需联网）：
   ```bash
   python3 -m pip install maix-lvgl==0.1.1
   ```
3. 填入密钥（不随仓库分发）：
   - `api_key.txt`：ModelBest 个人 API Key（一行）
   - `amap_key.txt`：高德开放平台 **Web端(JS API)** Key 与安全密钥，第 1 行 Key，第 2 行安全密钥
4. 刷新应用列表：
   ```bash
   python3 /maixapp/apps/gen_app_info.py
   ```
5. 开机自启：`/maixapp/auto_start.txt` 写入 `carestar`（一行），重启 `launcher.service` 即直接进入守护星首页。
6. 直接调试（不经过启动器，先 `systemctl stop launcher.service`）：
   ```bash
   cd /maixapp/apps/carestar && python3 main.py
   ```

## GPS 模块接线（UART2）

| GPS 模块 | MaixCAM2（左侧 2×6P 2.54mm 排针） |
|---|---|
| VCC | 3V3（模块要求 5V 时接右侧排针 5V） |
| GND | GND |
| TXD | B1（UART2_RX） |
| RXD | B0（UART2_TX） |
| PPS | 不接（可选） |

波特率默认 9600。注意不要占用 UART4（A21/A22，MaixVision 通信口）与 UART0（调试串口）。

## 桌面预览（可选）

Windows/Linux 上安装 Python 3.13、`maix-lvgl==0.1.1`、`pillow` 后可直接 `python main.py` 以 SDL 窗口预览（桌面无 FreeType 时用 Pillow 渲染文字；无摄像头/GPS 时使用模拟状态）。

## 第三方服务

- ModelBest MAP：`MiniCPM-o-4.5-Realtime`（实时语音转写，WSS `/v1/realtime?mode=audio`）、`MiniCPM-V-4.7-35B-A3B`（地点提取）
- 高德地图 Web 服务：地点检索 `place/text`、周边公交站 `place/around`、步行 `direction/walking`、公交 `direction/transit/integrated`、公交线路 `bus/linename`
- 天气：Open-Meteo
