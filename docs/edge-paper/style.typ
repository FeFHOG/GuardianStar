#let manuscript(body) = {
  set document(title:"中文语音指令的联合意图识别与槽位抽取",author:"GuardianStar 项目组")
  set page(paper:"a4",margin:(x:(210mm - 456pt)/2,top:63pt,bottom:64pt),numbering:"1",number-align:center)
  set text(font:("Libertinus Serif","Noto Serif CJK SC"),size:11pt,lang:"zh",fill:rgb("#121212"))
  set par(justify:true,leading:6.6pt,spacing:8pt,first-line-indent:2em)
  set heading(numbering:"1.1")
  show heading.where(level:1): it => block(above:15pt,below:9pt,sticky:true)[#text(size:14pt,weight:"bold")[#context counter(heading).display("1") #h(6pt) #it.body]]
  show heading.where(level:2): it => block(above:11pt,below:6pt,sticky:true)[#text(size:11.3pt,weight:"bold")[#context counter(heading).display("1.1") #h(4pt) #it.body]]
  set math.equation(numbering:"(1)")
  set figure(gap:6pt)
  show figure.caption: set text(size:9.3pt)
  show figure.caption: set par(leading:4pt,first-line-indent:0pt)
  show figure.where(kind:table): set figure.caption(position:top)
  set table(stroke:none,inset:(x:5pt,y:4pt))
  show table: set text(size:9.5pt)
  show figure: set block(above:12pt,below:12pt)
  show link: set text(fill:rgb("#233e62"))
  body
}
#let top=table.hline(stroke:.75pt)
#let mid=table.hline(stroke:.4pt)
#let bottom=table.hline(stroke:.75pt)
#let pct(x,n)=str(calc.round(100*x/n,digits:1))+"%"
#let f(x)=str(calc.round(x,digits:3))
