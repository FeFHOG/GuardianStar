#let mat(m,name)=block(width:213pt)[
  #set text(size:9pt,font:("Libertinus Serif","Noto Serif CJK SC"))
  #set par(first-line-indent:0pt)
  #let axis=("家","地","车","信","话","聊","问","拒")
  #align(center)[*#name*]
  #v(1pt)
  #grid(columns:(23pt,)+(22pt,)*8,rows:(15pt,)*9,gutter:.7pt,align:center+horizon,
    [],..axis.map(n=>[#n]),
    ..range(8).map(i=>(([#axis.at(i)],)+range(8).map(j=>{
      let v=m.at(i).at(j)
      let shade=if v==0 {rgb("#f6f6f5")} else if i==j {rgb("#244e72").lighten((16 - v)*4%)} else {rgb("#bb6836").lighten((82 - 9*v)*1%)}
      block(width:100%,height:100%,fill:shade)[#align(center+horizon)[#if v>0 {text(fill:if i==j and v>=8 {white} else {black},str(v))}]]
    }))).flatten())
]
#let pair(r)=grid(columns:(1fr,1fr),align:center,column-gutter:12pt,mat(r.blind.v1.matrix,"(a)  第一版 LoRA"),mat(r.blind.v2.matrix,"(b)  联合模型"))

#let training(loss) = block(width:421pt,height:166pt)[
  #set text(size:9pt)
  #let colours=(rgb("#25547d"),rgb("#b15b2a"),rgb("#34735b"))
  #let names=("意图分类","字符标注","通信方式")
  #let y(l)=10pt - calc.log(l)*63pt
  #let x(i)=32pt+i*58pt
  #for val in (1,.5,.2,.1,.05,.02,.01){
    place(top+left,dy:y(val) - 5pt,box(width:24pt)[#align(right)[#val]])
    place(top+left,dx:29pt,dy:y(val),line(length:293pt,stroke:.4pt+rgb("#ccd1d4")))
  }
  #for i in range(6){
    place(top+left,dx:x(i) - 2.5pt,dy:141pt,[#(i+1)])
  }
  #place(top+left,dx:160pt,dy:154pt,[训练轮次])
  #let mark(x,y,j)=place(top+left,dx:x - 2.6pt,dy:y - 2.6pt,if j==0 {circle(radius:2.6pt,fill:colours.at(j))} else if j==1 {square(size:5.2pt,stroke:.95pt+colours.at(j),fill:white)} else {rotate(45deg,square(size:5.2pt,fill:colours.at(j)))})
  #for j in range(3) {
    let col=colours.at(j)
    for i in range(1,6) {
      place(top+left,line(start:(x(i - 1),y(loss.at(i - 1).at(j))),end:(x(i),y(loss.at(i).at(j))),stroke:1.15pt+col))
    }
    for i in range(6) {mark(x(i),y(loss.at(i).at(j)),j)}
    let h=35pt+j*18pt
    place(top+left,dx:344pt,dy:h,line(length:19pt,stroke:1.15pt+col))
    mark(353.5pt,h,j)
    place(top+left,dx:369pt,dy:h - 5pt,[#names.at(j)])
  }
]
