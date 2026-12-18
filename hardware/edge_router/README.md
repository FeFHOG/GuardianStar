# 守护星端侧路由模型 v1

[Colab 实验记录](https://colab.research.google.com/drive/1_oK_TonBhHXBH-CdvjSYNE_YRDwnSb2X) · [基座](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) · [应用表](../voice/applications.toml)

## 使用范围

本模型只识别单轮中文转写对应的候选应用。以 router.py 中固定的提示、标签顺序及模板为准，读取下一个词元 A 至 H 的相对分数。不可用自由生成替代评分。适配器依赖指定版本的 Qwen2.5-0.5B-Instruct，未合并或量化，当前仅用于模拟候选分发。

| 字母 | 标签 | 微调后正确数 |
|---|---|---:|
| A | NAV_HOME | 12/12 |
| B | NAV_DESTINATION | 12/12 |
| C | BUS_QUERY | 12/12 |
| D | MSG_CONTACT | 11/12 |
| E | CALL_CONTACT | 9/12 |
| F | COMPANION_CHAT | 12/12 |
| G | CLARIFY | 8/12 |
| H | UNSUPPORTED | 10/12 |

## 复现与验收

在本目录运行，前两条只需 Python 3.11+ 标准库。verify.py 核对原始 ZIP 的 SHA-256、语料、代码、权重结构、有限值和逐样本分数，并从校验通过的原包恢复 artifacts。replay.py 直接使用已保存的输出和当前应用表模拟选路。后两条可在独立模型环境里验证新句子，首次加载需要获取基座。树莓派未实测。

~~~bash
python verify.py
python replay.py
python -m pip install -r requirements.txt
python router.py artifacts/adapter "带我回家" "我在等七路车，还要多久" "我想找人说说话"
~~~

原始交付包 GuardianStar-0.5B-LoRA.zip 包含适配器、代码、数据和评分记录。请从本目录运行示例，router.py 的命令行模式会读取上级 voice 目录的应用表。离线环境需提前缓存基座和分词器。重新训练使用 GuardianStar-Router.ipynb 的展开版，选择 T4 并在干净的临时环境中运行，避免覆盖已有实验结果。Colab 训练时 pip 提示预装 Gradio 和 Diffusers 的 Hub 依赖版本不匹配，这两个库没有参与训练。

## 固定实验

两名 Luna 分别生成训练语料与留出集。训练前做标签审核、补充口语与范围外指令，按去标点和空白的文本排除交叉重复。最终 797 条训练、96 条留出，每个测试类别 12 条。两组均为合成语料，有相近句式，未覆盖真实麦克风、方言、转写噪声或多轮上下文。未用留出集选择轮次。未比较更大模型。

同一输入和评分方法下，基座 23/96，宏 F1 0.1807，LoRA 86/96，宏 F1 0.8949。24 条应澄清或不支持的请求中，错误选中应用的数量从 22 降至 5。对比训练前后原始八分类结果，不含参数抽取。逐句预测见 artifacts/base.json、lora.json、reload.json。重新载入后 96 个首选标签均一致。

Colab T4，基座修订 7ae557604adf67be50417f59c2c2f167def9a775，LoRA q_proj、v_proj，秩 8，alpha 16，dropout 0.05。540672 个可训练参数。种子 42，AdamW 学习率 0.00025，批量 16，四轮平均损失 1.24313、0.34547、0.16073、0.11394，训练部分约 254 秒。权重文件 2175168 字节，不含基座。

## 分发限制

按现有路由器的 0.85 阈值做探索性回放，LoRA 正确选中 62/72 个应用请求，另 10 个没有选中。24 个非执行请求仍误选 3 个，包括否定回家、缺少公交线路和同时要求查车与发消息。相对分数未经校准，不能单凭阈值触发操作。

实际接入前需校验否定和多指令、线路及联系人等必填项，通话与发信需用户确认。保留既有紧急求助通道。此实验没有连接 RabbitMQ、发送消息、发起呼叫或修改设备配置。
