(() => {
"use strict";

const $ = id => document.getElementById(id);
const colors = ["#a2e65d","#6fb4e8","#edb36a","#c7a0ef","#55d5c2","#f18d8e","#f0da76","#81adb4","#99a0ed","#d5a991","#9bd3ef","#cfda98"];
const svgNS = "http://www.w3.org/2000/svg";
const W = 640, H = 340, left = 60, right = 22, top = 34, bottom = 65;
const nodes = new Map();
let lastRevision = -1;
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
function svg(tag, attrs = {}, text = null) {
  const node = document.createElementNS(svgNS, tag);
  for (const [k,v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== null) node.textContent = text;
  return node;
}
function fmt(n) {
  if (n === 0) return "0";
  if (Math.abs(n) >= 1e12 || Math.abs(n) < .001) return n.toExponential(2);
  return new Intl.NumberFormat("en-US",{maximumFractionDigits: Math.abs(n) < 1 ? 3 : 1,notation: Math.abs(n)>=1e6?"compact":"standard"}).format(n);
}
function short(s, max=17) {return s.length > max ? s.slice(0,max-1)+"…" : s;}
function connection(text,live) {
  const div=$("connection"); div.className=live?"live":"";
  div.replaceChildren(document.createElement("i"),document.createTextNode(" "+text));
}
function animate(el, frames, options={}) {
  if (!reduced) el.animate(frames,{duration:550,easing:"cubic-bezier(.2,.8,.2,1)",...options});
}
function addLegend(legend,name,i){
  const item=document.createElement("span");item.className="legend-item";
  const symbol=svg("svg",{viewBox:"0 0 10 10",width:10,height:10});
  symbol.setAttribute("class","swatch");
  symbol.append(svg("rect",{width:10,height:10,rx:2,fill:colors[i]}));
  item.append(symbol,document.createTextNode(name));legend.append(item);
}
function renderSpec(card, spec) {
  const signature = JSON.stringify(spec);
  if (card.signature === signature) return;
  card.signature = signature;
  const plot=card.plot;
  plot.replaceChildren();
  const drawn=new Map();
  for(const m of spec.marks) {
    const node=svg(m.tag,m.attrs,m.text??null);
    if(m.title)node.append(svg("title",{},m.title));
    plot.append(node);
    const key=m.key, previous=key&&card.drawn?.get(key), current=JSON.stringify(m.attrs);
    if(key)drawn.set(key,current);
    if(m.animation==="draw"&&previous!==current&&!reduced){
      const length=node.getTotalLength();
      if(length>0)animate(node,[{strokeDasharray:length+" "+length,strokeDashoffset:length},{strokeDasharray:length+" "+length,strokeDashoffset:0}],{duration:620});
    }else if((m.animation==="grow-up"||m.animation==="grow-down")&&previous!==current){
      const origin=m.animation==="grow-up"?"bottom":"top";
      animate(node,[{transform:"scaleY(.01)",transformOrigin:origin,transformBox:"fill-box"},
                    {transform:"scaleY(1)",transformOrigin:origin,transformBox:"fill-box"}]);
    }else if(m.animation==="fade"&&previous!==current){
      animate(node,[{opacity:0},{opacity:1}]);
    }
  }
  card.drawn=drawn;
}
function render(chart) {
  let card=nodes.get(chart.id);
  if(!card){
    const root=document.createElement("section");root.className="chart";root.dataset.chartId=chart.id;
    const heading=document.createElement("h2");
    const unit=document.createElement("p");unit.className="unit";
    const plot=svg("svg",{viewBox:"0 0 "+W+" "+H,role:"img"});
    const legend=document.createElement("div");legend.className="legend";
    root.append(heading,unit,plot,legend);$("charts").append(root);
    card={root,heading,unit,plot,legend,bars:new Map()};nodes.set(chart.id,card);
  }
  card.heading.textContent=chart.title;
  card.unit.textContent=chart.unit||" ";
  const plot=card.plot;
  plot.setAttribute("aria-label",chart.title+" ("+chart.kind+" chart)");
  if(chart.plot){
    plot.setAttribute("aria-label",chart.title+". "+chart.plot.description);
    card.legend.replaceChildren();
    if(chart.plot.legend)for(const [i,s] of chart.series.entries())addLegend(card.legend,s.name,i);
    renderSpec(card,chart.plot);
    return;
  }
  plot.replaceChildren();
  card.legend.replaceChildren();
  chart.series.forEach((s,i)=>{
    const item=document.createElement("span");item.className="legend-item";
    // Keep colors in SVG attributes, so strict CSP needs no inline styles.
    const symbol=svg("svg",{viewBox:"0 0 10 10",width:10,height:10});
    symbol.setAttribute("class","swatch");
    symbol.append(svg("rect",{width:10,height:10,rx:2,fill:colors[i]}));
    item.append(symbol,document.createTextNode(s.name));card.legend.append(item);
  });
  const values=chart.series.flatMap(s=>s.values).filter(v=>v!==null);
  if(values.length===0 || chart.labels.length===0){
    plot.append(svg("text",{x:W/2,y:H/2,"text-anchor":"middle",class:"empty"},"Waiting for data"));
    card.bars=new Map();return;
  }
  const min=Math.min(0,...values),max=Math.max(0,...values);
  const lo=min===max?min-1:min,hi=min===max?max+1:max;
  const innerW=W-left-right,innerH=H-top-bottom;
  const y=v=>top+(hi-v)/(hi-lo)*innerH;
  const zero=y(0);
  for(let k=0;k<=4;k++){
    const v=lo+(hi-lo)*k/4,yy=y(v);
    plot.append(svg("line",{x1:left,x2:W-right,y1:yy,y2:yy,class:"grid"}));
    plot.append(svg("text",{x:left-9,y:yy+4,"text-anchor":"end",class:"axis"},fmt(v)));
  }
  plot.append(svg("line",{x1:left,x2:W-right,y1:zero,y2:zero,class:"zero"}));
  const groups=chart.labels.length,groupW=innerW/groups;
  const x=i=>left+groupW*(i+.5);
  const step=Math.max(1,Math.ceil(groups/8)), labelWidth=groups>4?8:17;
  chart.labels.forEach((l,i)=>{if(i%step===0 || i===groups-1)plot.append(svg("text",{x:x(i),y:H-bottom+24,"text-anchor":"middle",class:"axis"},short(l,labelWidth)));});
  const nextBars=new Map();
  chart.series.forEach((s,j)=>{
    if(chart.kind==="bar"){
      const width=Math.max(.7,Math.min(64,groupW*.72/Math.max(1,chart.series.length)));
      s.values.forEach((v,i)=>{
        if(v===null)return;
        const bx=x(i)+(j-(chart.series.length-1)/2)*width-width*.45;
        const yy=Math.min(zero,y(v)),height=Math.max(.7,Math.abs(y(v)-zero));
        const key=JSON.stringify([s.name,chart.labels[i],i]);
        const prior=card.bars.get(key);
        const rect=svg("rect",{x:bx,y:yy,width:width*.88,height,rx:2,fill:colors[j],class:"bar","data-value":v});
        rect.append(svg("title",{},s.name+" · "+chart.labels[i]+": "+v+" "+chart.unit));
        plot.append(rect);
        const oldHeight=prior?prior.height:.7, oldY=prior?prior.y:zero;
        animate(rect,[{transform:`translateY(${oldY-yy}px) scaleY(${oldHeight/height})`,transformOrigin:"top"},{transform:"translateY(0px) scaleY(1)",transformOrigin:"top"}]);
        if(groups*chart.series.length<=12){
          const ty=v>=0?yy-8:yy+height+16;plot.append(svg("text",{x:bx+width*.44,y:ty,"text-anchor":"middle",class:"value"},fmt(v)));
        }
        nextBars.set(key,{y:yy,height});
      });
    }else{
      let path="",prev=false;
      s.values.forEach((v,i)=>{if(v===null){prev=false;return;}path+=(prev?" L":" M")+x(i)+" "+y(v);prev=true;});
      if(path){
        const line=svg("path",{d:path,fill:"none",stroke:colors[j],"stroke-width":2.8,"stroke-linecap":"round","stroke-linejoin":"round"});
        plot.append(line);const total=line.getTotalLength();
        if(total>0 && !reduced) line.animate([{strokeDasharray:total+" "+total,strokeDashoffset:total},{strokeDasharray:total+" "+total,strokeDashoffset:0}],{duration:650,easing:"ease-out"});
      }
      if(groups<=40)s.values.forEach((v,i)=>{if(v!==null){const dot=svg("circle",{cx:x(i),cy:y(v),r:3.5,fill:colors[j]});dot.append(svg("title",{},s.name+" · "+chart.labels[i]+": "+v+" "+chart.unit));plot.append(dot);animate(dot,[{opacity:0},{opacity:1}]);}});
    }
  });
  card.bars=nextBars;
}
const source=new EventSource(location.pathname.replace(/\/$/,"")+"/events");
source.onopen=()=>connection("Live",true);
source.onerror=()=>connection("Reconnecting",false);
source.onmessage=event=>{
  const state=JSON.parse(event.data);
  if(state.revision<=lastRevision)return;
  lastRevision=state.revision;$("title").textContent=state.title;
  $("revision").textContent="Revision "+state.revision;
  const empty=$("empty");if(empty&&state.charts.length)empty.remove();
  state.charts.forEach(render);
  connection("Live",true);
};

})();
