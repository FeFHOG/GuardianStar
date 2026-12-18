# GuardianStar 中文预印本

使用 Typst 0.15.1。文本和公式在 article.typ，版式在 style.typ，图 1 在 architecture.typ，图 2、图 3 在 figures.typ。results.json 是研究包中 audit.py 的输出。正文、图注及数据解读对应当前冻结的实验。正文为中文研究稿，未声明已投稿、发表或通过同行评议。

在解压后的论文目录执行以下命令，全部字体来自随包字体与 Typst 内置字体。

~~~powershell
D:\Typst\typst.exe compile --ignore-system-fonts --font-path fonts article.typ article.pdf
D:\Typst\typst.exe compile --ignore-system-fonts --font-path fonts figure1.typ figure1.svg
D:\Typst\typst.exe compile --ignore-system-fonts --font-path fonts figure1.typ figure1.pdf
~~~

图 1 从下向上阅读。架构按 joint.py 中的模型实现重新绘制，例句展示目标标注。分词按 Qwen2.5-0.5B-Instruct 词表核对。图中未画出归一化和丢弃层。

排版参考 [LoRA](https://arxiv.org/abs/2106.09685) 的单栏预印本和 [BERT for Joint Intent Classification and Slot Filling](https://arxiv.org/abs/1902.10909) 的序列标注示意图。未复用原文插图。所附 Noto Serif CJK SC 与 Noto Sans CJK SC 按 fonts/LICENSE 分发。
