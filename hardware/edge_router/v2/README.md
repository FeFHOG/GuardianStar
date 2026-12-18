# GuardianStar 0.5B 联合路由器 v2

从本目录运行。模型使用固定基座 Qwen/Qwen2.5-0.5B-Instruct 修订 7ae557604adf67be50417f59c2c2f167def9a775。artifacts/adapter 和 artifacts/heads.safetensors 必须配套加载。权重仅含增量，首次推理需要获取基座。当前为候选分发实验，不连接真实设备和 RabbitMQ。

## 运行与复算

Python 3.11 以上。以下前三条仅需标准库，不会联网。audit.py 会检查训练包和 CPU 结果的哈希，恢复 artifacts 下的实验原件，复核冻结版本、语料和评分，重建逐样本记录以及论文的 results.json。

~~~bash
python audit.py
python test_review.py
python review_replay.py
~~~

完整推理使用独立 Python 环境。Windows 上请把 Python、临时目录、缓存和模型全部放在 D 盘。PowerShell 示例假定已在 D 盘项目根目录，已安装 D 盘 Python。

~~~powershell
Set-Location D:\Projects\GuardianStar\hardware\edge_router\v2
$cache = Join-Path (Get-Location) ".cache"
New-Item -ItemType Directory -Force -Path $cache | Out-Null
$env:HF_HOME = $cache
$env:TORCH_HOME = $cache
$env:PIP_CACHE_DIR = $cache
$env:TEMP = $cache
$env:TMP = $cache
D:\Anaconda\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ..\requirements.txt
.\.venv\Scripts\python.exe simulate.py "帮我给女儿发条语音，说我平安到家了" "查查几路车" "带我回家"
~~~

模拟接口只返回候选队列、路由键、参数和是否需要确认。clarify 及 unsupported 的队列均为空。给家人发信和通话必须另行核实联系人、方式和消息内容。不要用分数直接执行操作。保留原有求助通道。

## 对照实验

- train.jsonl 共 1,553 句。prepare.py 由旧语料和 Luna 生成的三批补充语料合并，过滤与旧回归集和新盲测集的归一化重合。只在源码副本运行准备和训练脚本，避免覆盖存档。
- Joint-v2.ipynb 在空白 T4 环境复现联合训练。最后的对照单元需要上一版 GuardianStar-0.5B-LoRA.zip。reference.py 输出字母序列，base.txt 和 v1.txt 是首次实验真实记录，顺序与 blind.jsonl 相同。旧回归集未标注槽位，原始 fit.py 输出的 regression exact 0 为缺少参考字段的占位结果，不能解释为完整匹配率，复核脚本只报告旧集的意图识别。
- Challenge.ipynb 在干净的 CPU 环境加载 gs-v2.zip 并复测。仅在 Colab 临时目录上传该包。prospective.json 为冻结后挑战集输出。errata.json 记录发现的一项错标，原始分数保留，另见 results.json 的 sensitivity。最终 simulate.py 在冻结校验层 dispatch.py 后另加了消息边界检查，属于看过挑战集后的修订，只在 review_replay.py 中报告，不计入独立评估。
- 评价单位为转写文本，未测真实老人语音、ASR 和树莓派。原始模型、固定规则和事后检查分开保存。新盲测的原始意图为 117/128，整句 101/128。挑战集固定校验整句 58/80，最终检查回放为 58/80，入选候选从 36 减到 35，仍有 5 条候选存在错误。
- 在线记录：[训练与复测](https://colab.research.google.com/drive/1YQBu8i0KTYf5BWyU_ni6toAZT0oDJcOd) · [CPU 挑战](https://colab.research.google.com/drive/1NMZocCBcS7biecQ5H1RdlWLXApwl4Lvr)。在线版本以分段输入传递权重，本地笔记本改用同一 SHA-256 的文件。Colab 固定依赖会提示与预装的 Gradio 和 Diffusers 版本冲突，实验未使用它们。重复训练可能有数值波动。

## 重新排版

进入 docs/edge-paper，执行以下命令。内附 Noto Sans CJK SC 字体及其许可证，使用 Typst 0.15.1 验证。

~~~powershell
D:\Typst\typst.exe compile --ignore-system-fonts --font-path fonts article.typ article.pdf
~~~

图表数值从项目的 results.json 生成。正文为本次实验的解释，重新训练后还需同步审订文字。
