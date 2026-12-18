// Coordinates in points. The character and BPE positions are separate axes.
#let architecture() = block(width: 456pt, height: 263pt)[
  #set text(font: ("Libertinus Serif","Noto Sans CJK SC"),size:8.5pt)
  #let ink = rgb("#20242b")
  #let steel = rgb("#536882")
  #let accent = rgb("#985224")
  #let blue = rgb("#dce8f5")
  #let gold = rgb("#f8e4cf")
  #let gray = rgb("#eef0f3")
  #let p(x,y)=(x*1pt,y*1pt)
  #let label(x,y,w,body,size:8.5pt,c:ink) = place(top+left,dx:(x - w/2)*1pt,dy:(y - 6)*1pt,box(width:w*1pt,height:12pt)[#align(center+horizon)[#text(size:size,fill:c,body)]])
  #let edge(a,b,x,y,c:steel,lw:.58pt,arrow:true,dashed:false)={
    place(top+left,line(start:p(a,b),end:p(x,y),stroke:(paint:c,thickness:lw,dash:if dashed {"dashed"} else {none})))
    if arrow {
      let d=calc.sqrt(calc.pow(x - a,2)+calc.pow(y - b,2))
      let u=(x - a)/d
      let v=(y - b)/d
      place(top+left,polygon(p(x,y),p(x - 3.6*u + 1.65*v,y - 3.6*v - 1.65*u),p(x - 3.6*u - 1.65*v,y - 3.6*v + 1.65*u),fill:c))
    }
  }
  #let tile(x,y,w,h,t,fill:gray,c:steel,size:8.5pt,r:1.6pt)={
    place(top+left,dx:(x - w/2)*1pt,dy:(y - h/2)*1pt,rect(width:w*1pt,height:h*1pt,fill:fill,stroke:.55pt+c,radius:r,inset:0pt))
    label(x,y,w,t,size:size)
  }
  #let node(x,y,fill:blue,c:steel)=place(top+left,dx:(x - 5.5)*1pt,dy:(y - 5.5)*1pt,circle(radius:5.5pt,fill:fill,stroke:.65pt+c))
  #label(42,7,84,[*a*　联合预测],size:9.3pt)
  #label(410,7,90,[*b*　低秩更新],size:9.3pt)
  #edge(358,1,358,258,c:rgb("#bdc1c7"),arrow:false)
  #for (y,t) in ((28,[字符标签]),(54,[正向]),(72,[反向]),(100,[字符表示]),(129,[词元对齐]),(156,[适配层]),(188,[冻结层]),(216,[冻结层]),(248,[输入词元])) {label(25,y,50,t,c:steel)}
  #let centers=(81,141,186,231,272,303,337)
  #let tokens=("告诉","儿子","我","到了","。","意图","：")
  #for (j,x) in centers.enumerate() {
    tile(x,248,(54,54,24,54,18,32,20).at(j),16,tokens.at(j),fill:if j < 4 {white} else {gray})
    edge(x,240,x,226)
    edge(x,206,x,197)
    edge(x,179,x,166)
  }
  #tile(201,216,298,20,[Qwen2.5  ·  Transformer  1–10],fill:gray)
  #tile(201,188,298,18,[],fill:gray)
  #label(282,188,116,[Transformer  11–12])
  #tile(201,156,298,20,[],fill:blue)
  #label(283,156,122,[13–24   +   LoRA $(Q,V)$])
  #edge(351,156,368,156,c:accent,arrow:false,dashed:true)
  #for (j,x) in centers.slice(0,4).enumerate(){
    edge(x+5,146,x+5,136)
    edge(x,202,x - 12,202,arrow:false,c:accent)
    edge(x - 12,202,x - 12,136,c:accent,lw:.65pt,dashed:true)
    tile(x,129,(51,51,31,51).at(j),13,[$u_#(j+1)$],fill:white)
  }
  #for i in range(7) {
    let x=66+i*30
    let src=centers.at((0,0,1,1,2,3,3).at(i))
    edge(src,122.5,x,108)
    tile(x,100,23,15,[$x_#(i+1)$],fill:white)
    edge(x,92.5,x,78)
    edge(x - 10,92.5,x - 10,61,arrow:false)
    edge(x - 10,61,x - 4,58)
    node(x,72,fill:gray)
    node(x,54)
    if i < 6 {
      edge(x+5.5,54,x+24.5,54)
      edge(x+24.5,72,x+5.5,72)
    }
    edge(x,48.5,x,36)
    edge(x+4,68,x+9,63,arrow:false)
    edge(x+9,63,x+9,36,c:steel,lw:.5pt)
    tile(x,28,24,15,("O","O","人","人","文","文","文").at(i),fill:if i < 2 {white} else if i < 4 {blue} else {gold},c:if i>=4 {accent} else {steel})
  }
  #edge(337,146,337,121)
  #tile(337,113,28,16,[$h_T$],fill:blue)
  #edge(337,105,337,91,arrow:false)
  #edge(285,91,337,91,arrow:false)
  #edge(285,91,285,74)
  #edge(334,91,334,74)
  #tile(285,65,40,18,[意图 · 8],fill:white)
  #tile(334,65,38,18,[方式 · 2],fill:white)
  #edge(285,56,285,37)
  #edge(334,56,334,37)
  #tile(285,28,40,17,[发消息],fill:gold,c:accent)
  #tile(334,28,38,17,[语音],fill:gold,c:accent)
  #label(408,29,90,[$y = W_0 x + alpha/r B A x$],size:8pt)
  #label(408,46,90,[$r=8, quad alpha=16$],size:8pt)
  #label(409,64,68,[$y$],size:10pt)
  #edge(408,82,408,72)
  #node(408,88,fill:white)
  #label(408,88,11,[$+$])
  #edge(384,181,384,150)
  #edge(384,124,384,88,arrow:false)
  #edge(384,88,402,88)
  #edge(432,181,432,168,c:accent)
  #edge(432,148,432,127,c:accent)
  #edge(432,107,432,88,c:accent,arrow:false)
  #edge(432,88,414,88,c:accent)
  #edge(384,181,432,181,arrow:false)
  #edge(408,198,408,181,arrow:false)
  #label(408,205,28,[$x$],size:10pt)
  #tile(384,137,32,26,[$W_0$],fill:gray,size:10pt)
  #place(top+left,polygon(p(415,168),p(449,168),p(439,148),p(425,148),fill:gold,stroke:.6pt+accent))
  #place(top+left,polygon(p(415,107),p(449,107),p(439,127),p(425,127),fill:gold,stroke:.6pt+accent))
  #label(432,158,20,[$A$],size:10pt)
  #label(432,117,20,[$B$],size:10pt)
  #label(384,221,38,[冻结],c:steel)
  #label(432,221,44,[可训练],c:accent)
  #edge(368,241,387,241,c:accent,dashed:true)
  #label(420,241,64,[第 10 层特征],size:7.4pt,c:accent)
]