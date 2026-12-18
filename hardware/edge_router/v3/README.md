# GuardianStar 端侧路由实验 V3

[中文讲义](../../../docs/edge-tutorial/tutorial.pdf) · [原始 Colab 记录](https://colab.research.google.com/drive/1vO1QAxap_iBm_EuRGjfSxNo1oXQQ7pL8)

仅读取文本，返回候选。没有实际通话、发送、导航或硬件部署。模型可能高分误判否定和通信模式，禁止把候选当作已确认指令。

## 无需 GPU 的复核

在当前目录运行以下命令，仅需 Python 3.11+ 标准库。先检查 manifest.json 中的 SHA-256，再运行评分。report.py 核验 v3.zip，比较未门控的意图和整帧，并统计门控候选、错误行号与配对检验。audit.py 事后单独复查第 60 句方向漏标，保持原文件不变。

    python verify.py
    python report.py
    python audit.py

|原标注，每组 160 句|意图正确|整帧正确|保留候选|其中错误|
|---|---:|---:|---:|---:|
|V2 历史 0.5B|142|114|101|23|
|V3 q25|154|141|89|4|
|V3 q35|147|132|108|16|

V3 两组均用 2870 训练、318 验证、160 独立合成测试，seed 42。V2 使用原模型的内置判定，未运行外部总线。第 60 句补标方向“广场”后，整帧正确数依次为 114、142、133。原始 V3 仅 q25 正确 18 句，仅 q35 正确 9 句，双侧精确 McNemar p=0.1221。测试集现已用于误差分析，下一轮改进应另取新集。

## 模型与复现

- v3.zip 里有 q25、q35 的 trainable.safetensors、model.json、dev.json、test.json，以及 v2-test.json。基础模型通过 network.py 中固定的仓库和版本加载。新任务头与 LoRA 一并保存，需要本项目的加载器。
- Reproduce.ipynb 是便于复跑的整理版，在全新 Colab GPU 上按顺序运行。它包含本次训练输入、原 V2 权重包和进程内 PEFT 兼容处理。整理版已静态检查和校验输入，不曾额外消耗额度从头重训。在线原始记录第一格的 V2 依赖报错在第二格复测成功。归档取第二格结果。
- 手动复现请使用同目录下的 train/dev/test.jsonl。训练环境 torch 2.14.1+cu130、transformers 5.5.4、accelerate 1.12.0、peft 0.19.1。按需安装相容的 torch。仅 V2 需要 PEFT 和来自 ../v2/ 的 gs-v2.zip，预装旧 torchao 的环境按笔记本对应格处理。
- 已保留原始数据生成结果 messages.jsonl、extra.jsonl。prepare.py 依赖仓库中 ../v2 数据和 ../../voice/applications.toml，重建训练及验证划分时使用原版本，详细过程见讲义。
- 在新的工作副本中可解压权重并模拟测试，首次需联网加载对应底座。CPU 路径尚未在树莓派上验证。

    python -m zipfile -e v3.zip runs
    python network.py runs/q25 "帮我给奶奶打个电话"
    python network.py runs/q35 "带我回家"

训练命令为 python fit.py q25 与 python fit.py q35，会覆盖当前 runs 中的相应目录，应在独立副本中复跑。训练缓存与时长不能用作树莓派推理速度。未测试量化与真实语音识别误差。
