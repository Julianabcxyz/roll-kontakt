"use strict";

// Keep the underlying coordinates fixed when the selection or camera changes.
const canvas = $('scatter3d');
const ctx = canvas.getContext('2d');
const clusterColors = ['#53dbc7','#fc987a','#a894ff','#75baff','#f2ce6b','#ed80bd','#a6da74'];
const sampleColors = ['#ff987a','#65decd','#536579'];
let field = [], projected = [], viewKey, map, coloring = 'cluster', highlight = null;
let yaw, pitch, zoom, animation, drag, frame;

function resetCamera() {
  stopRotation();
  yaw = -.53; pitch = .32; zoom = 1;
  requestDraw();
}
function requestDraw() {
  if (!frame) frame = requestAnimationFrame(drawField);
}
function stopRotation() {
  cancelAnimationFrame(animation);
  animation = null;
  $('fieldAuto').setAttribute('aria-pressed', false);
}
function zoomField(on) {
  if (on) enlarge(false);
  document.body.classList.toggle('wideField',on);
  $('fieldExpand').setAttribute('aria-pressed',on);
  $('fieldExpand').title = on ? 'Återställ 3D-vyn (Esc)' : 'Förstora 3D-vyn';
  $('fieldExpand').setAttribute('aria-label', $('fieldExpand').title);
  if(on) document.querySelector('.field3d').scrollIntoView({block:'nearest'});
  requestDraw();
}
function scaleZoom(factor) {
  zoom = Math.max(.35, Math.min(8,zoom*factor));
  requestDraw();
}
function syncGraphs() {
  const key = $('study').value;
  if (key !== viewKey) {
    viewKey = key;
    map = cellMaps[key];
    highlight = null;
    coloring = map?.clusters ? 'cluster' : 'sample';
    resetCamera();
  }
  $('colorBy').hidden = !map;
  $('fieldTitle').textContent = map ? 'Cellkarta' : s.bulk ? 'Gener i 3D' : 'Genpar i 3D';
  $('probe').hidden = true;
  field = [];
  if (map) {
    const bits = gene.split(' + ').reduce((mask,g)=>mask | (1 << map.genes.indexOf(g)),0);
    for(const [side, group] of Object.entries(map.groups)) {
      for(const [id, coords] of Object.entries(group)) {
        const sample = mode[0]===side && $('a').value===id ? 0 : mode[1]===side && $('b').value===id ? 1 : 2;
        for(let i=0;i<coords.length;i+=4) {
          const cluster = map.clusters?.[side][id][i/4];
          const detected = (coords[i+3] & bits) === bits;
          const bin = {sample,cluster,gene:detected?0:1}[coloring];
          field.push({x:coords[i],y:coords[i+1],z:coords[i+2],bin,id,side,cluster,detected});
        }
      }
    }
    $('fieldMeta').textContent = map.method+'  ·  '+fmt(map.count)+' av '+fmt(map.total)+' celler';
  } else {
    // Aggregate-only sources have no cell coordinates. Each point is a gene or pair.
    for (const {g,x,y,d} of visible) {
      const vals = matrixRows.map(({r})=>value(r,g)).sort((a,b)=>a-b);
      const half = Math.floor(vals.length/2);
      const z = (vals[half]+vals.at(-half-1))/2;
      field.push({x,y,z,g,bin:d>0?0:d<0?1:2});
    }
    $('fieldMeta').textContent = 'X = A   ·   Y = B   ·   Z = median'+(s.bulk?' (log₂)':' (%)');
  }
  for(const btn of $('colorBy').children) {
    btn.disabled = btn.dataset.color==='cluster' && !map?.clusters;
    btn.setAttribute('aria-pressed',btn.dataset.color===coloring);
  }
  setLegend();
  normalizeField();
  requestDraw();
  drawComparison();
}
function setLegend() {
  const names = !map ? ['A > B','B > A','A = B'] : coloring==='cluster' ? clusterColors.map((_,i)=>'K'+(i+1)) :
    coloring==='sample' ? ['Prov A','Prov B','Övriga'] : ['Båda RNA','Övriga'];
  const colors = coloring==='cluster' ? clusterColors : coloring==='gene' ? ['#ffcd67','#496282'] : sampleColors;
  const counts = names.map(()=>0);
  for(const p of field){p.color = colors[p.bin]; counts[p.bin]++;}
  if(!counts[highlight]) highlight=null;
  const legend = $('fieldLegend');
  legend.replaceChildren();
  const update = () => {
    for(const [i,btn] of [...legend.children].entries()) btn.setAttribute('aria-pressed',i===highlight);
    $('fieldReadout').textContent = highlight!==null ? names[highlight]+' · '+fmt(counts[highlight])+(map?' celler i kartan':' punkter') :
      !map ? (s.bulk?'En punkt per gen':'En punkt per genpar')+' · Markering visar vald rad' :
      coloring==='cluster' ? '7 beräknade kluster · Dra för att rotera' : coloring==='gene' ? gene+' · '+fmt(counts[0])+' träffar i kartan' :
      'A · '+fmt(counts[0])+' celler    B · '+fmt(counts[1])+' celler i kartan';
    requestDraw();
  };
  names.forEach((name,i)=>{
    const btn = node('button','',name);
    const swatch=node('i');swatch.style.color=colors[i];btn.prepend(swatch);
    btn.title=name+' · '+fmt(counts[i]);
    btn.disabled=!counts[i];
    btn.onclick=()=>{highlight=highlight===i?null:i;update();};
    legend.append(btn);
  });
  update();
}
function normalizeField() {
  // Preserve relative distances by using one scale for all three dimensions.
  const bounds = ['x','y','z'].map(k=>{
    const xs = field.map(p=>p[k]);
    return [Math.min(...xs),Math.max(...xs)];
  });
  const max = Math.max(.000001,...bounds.map(([lo,hi])=>map?hi-lo:hi));
  for(const p of field) {
    p.xyz = ['x','y','z'].map((k,i)=>(2*p[k]-(map?bounds[i][0]+bounds[i][1]:max))/max);
  }
}
function drawField() {
  frame = null;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h || !field.length) return;
  const meta = $('fieldMeta');
  const metaRight = meta.offsetLeft + meta.offsetWidth + 6;
  const metaBottom = meta.offsetTop + meta.offsetHeight;
  const pixelRatio = Math.min(2,window.devicePixelRatio || 1);
  if(canvas.width!==Math.round(w*pixelRatio)||canvas.height!==Math.round(h*pixelRatio)) {
    canvas.width=Math.round(w*pixelRatio); canvas.height=Math.round(h*pixelRatio);
  }
  ctx.setTransform(pixelRatio,0,0,pixelRatio,0,0);
  ctx.clearRect(0,0,w,h);
  const sy=Math.sin(yaw),cy=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);
  const scale = Math.min(w*.37,h*(map ? .415 : .292))*zoom;
  function project(x,y,z) {
    const u=x*cy+z*sy,v=z*cy-x*sy,depth=v*cp+y*sp;
    const k=scale*4.8/(4.8-depth);
    return [w/2+u*k,h/2-(y*cp-v*sp)*k,depth];
  }
  function line(a,b,color) {
    ctx.beginPath();ctx.moveTo(...project(...a).slice(0,2));ctx.lineTo(...project(...b).slice(0,2));
    ctx.strokeStyle=color;ctx.lineWidth=.75;ctx.stroke();
  }
  for(let i=-1;i<=1;i+=.25){
    line([i,-1,-1],[i,-1,1],'#243547');line([-1,-1,i],[1,-1,i],'#243547');
  }
  for(let i=0;i<3;i++) {
    const end=[-1,-1,-1];end[i]=1;
    line([-1,-1,-1],end,'#536a82');
    const [x,y]=project(...end);
    ctx.fillStyle='#91a9bd';ctx.font='11px Consolas,monospace';
    if(x>=0 && x<w-22 && y>=0 && y<h) {
      const top = x < metaRight ? metaBottom + 15 : 14;
      ctx.fillText((map?['t1','t2','t3']:['A','B','Med'])[i],x+3,Math.max(top,y-4));
    }
  }
  projected = field.map(p=>{
    const [x,y,z]=project(...p.xyz);
    const bright=highlight!==null ? p.bin===highlight : !map || coloring==='cluster' || (coloring==='sample'?p.bin!==2:p.detected);
    return {x,y,z,p,bright};
  }).sort((a,b)=>a.bright-b.bright || a.z-b.z);
  let marked;
  for(const point of projected) {
    const {x,y,z,p,bright}=point;
    if (x<0||x>w||y<0||y>h)continue;
    ctx.globalAlpha=bright?Math.min(1,.84+.14*z):.26;
    ctx.fillStyle=p.color;
    const radius=map?Math.max(.8,(bright?1.65:1.1)*Math.sqrt(zoom)*(1+.22*z)*Math.min(1.5,h/260)):4;
    ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);ctx.fill();
    if(p.g===gene)marked=point;
  }
  ctx.globalAlpha=1;
  if(marked){ctx.beginPath();ctx.arc(marked.x,marked.y,7,0,2*Math.PI);ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.stroke();}
}
function probePoint(e) {
  const box=canvas.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;
  let best=64,hit;
  for(const q of projected) {
    const d=(x-q.x)**2+(y-q.y)**2;
    if(d<=best){best=d;hit=q.p;}
  }
  const tip=$('probe');tip.hidden=!hit;
  if(hit) {
    tip.textContent=map ? shortId(hit.id)+' · '+label(hit.side)+(hit.cluster==null?'':' · K'+(hit.cluster+1))+' · '+(hit.detected?'Båda RNA':'Ej båda RNA') :
      hit.g+' · A '+fmt(hit.x)+' · B '+fmt(hit.y)+' · Median '+fmt(hit.z);
    tip.style.left=Math.max(2,Math.min(x+12,box.width-tip.offsetWidth-4))+'px';
    tip.style.top=Math.max(0,y-tip.offsetHeight-8)+'px';
  }
  return hit;
}
canvas.onpointerdown=e=>{
  stopRotation(); canvas.setPointerCapture(e.pointerId);
  drag={x:e.clientX,y:e.clientY,yaw,pitch}; $('probe').hidden=true;
};
canvas.onpointermove=e=>{
  if(!drag){probePoint(e);return;}
  yaw=drag.yaw+(e.clientX-drag.x)*.009;pitch=drag.pitch+(e.clientY-drag.y)*.009;requestDraw();
};
canvas.onpointerup=e=>{
  if(drag && Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<4) {
    const hit=probePoint(e);
    if(hit?.g)chooseGene(hit.g);
  }
  drag=null;
};
canvas.onlostpointercapture=()=>drag=null;
canvas.onpointerleave=()=>{$('probe').hidden=true;};
canvas.onwheel=e=>{if(!e.ctrlKey){e.preventDefault();scaleZoom(e.deltaY<0?1.12:1/1.12);}};
canvas.onkeydown=e=>{
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const key=e.key;
  if(!['+','=','-','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home'].includes(key))return;
  e.preventDefault();stopRotation();
  if(key==='Home')resetCamera();
  if(['+','=','-'].includes(key))scaleZoom(key==='-'?1/1.2:1.2);
  yaw+=({ArrowLeft:-.13,ArrowRight:.13}[key]||0);pitch+=({ArrowUp:-.13,ArrowDown:.13}[key]||0);
  requestDraw();
};
$('zoomIn').onclick=()=>scaleZoom(1.22);
$('zoomOut').onclick=()=>scaleZoom(1/1.22);
$('fieldReset').onclick=resetCamera;
$('fieldExpand').onclick=()=>zoomField(!document.body.classList.contains('wideField'));
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('modal').open&&document.body.classList.contains('wideField'))zoomField(false);
});
$('fieldAuto').onclick=()=>{
  if(animation)return stopRotation();
  $('probe').hidden=true;
  $('fieldAuto').setAttribute('aria-pressed',true);
  let before=performance.now();
  function spin(t){yaw+=Math.min(50,t-before)*.00036;before=t;requestDraw();animation=requestAnimationFrame(spin);}
  animation=requestAnimationFrame(spin);
};
for(const btn of $('colorBy').children)btn.onclick=()=>{
  coloring=btn.dataset.color;highlight=null;syncGraphs();
};

function drawComparison() {
  const svg=$('comparison'),w=svg.clientWidth,h=svg.clientHeight;
  if(!w||!h||!visible.length)return;
  svg.replaceChildren();
  function add(tag,attrs,text) {
    const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,val] of Object.entries(attrs))el.setAttribute(key,val);
    if(text!=null)el.textContent=text;
    svg.append(el);return el;
  }
  const peak=Math.max(.01,...visible.flatMap(({x,y})=>[x,y]));
  const step=[.005,.01,.025,.05,.1,.2,.25,.5,1,2,2.5,3,4,5,10,15,20,25].find(n=>n*4>=peak)??peak/4;
  const X=x=>38+(w-57)*x/(step*4),Y=y=>h-25-(h-42)*y/(step*4);
  $('scatterUnit').textContent=s.bulk?'log₂(CPM + 1)':'Andel celler (%)';
  for(let i=0;i<=4;i++) {
    const n=step*i;
    add('path',{d:'M'+X(n)+' 17V'+Y(0)+'M38 '+Y(n)+'H'+X(step*4),class:'gridline'});
    add('text',{x:X(n),y:h-8,'text-anchor':'middle'},fmt(n));
    add('text',{x:30,y:Y(n)+4,'text-anchor':'end'},fmt(n));
  }
  add('path',{d:'M38 '+Y(0)+'L'+X(step*4)+' 17',class:'diagonal'});
  add('text',{x:8,y:11,class:'b'},'B');add('text',{x:w-9,y:h-8,class:'a'},'A');
  const report=({g,x,y})=>{$('scatterReadout').textContent=g+'   /   A '+fmt(x)+unit()+'   B '+fmt(y)+unit();};
  const active=visible.find(r=>r.g===gene);
  report(active);
  for(const r of [...visible.filter(r=>r!==active),active]) {
    const {g,x,y,d}=r;
    const dot=add('circle',{cx:X(x),cy:Y(y),r:r===active?5:3.7,fill:sampleColors[d>0?0:d<0?1:2],
      'data-gene':g,tabindex:0,role:'button','aria-label':g+' · A '+fmt(x)+' · B '+fmt(y),'aria-pressed':r===active});
    dot.onpointerenter=dot.onfocus=()=>report(r);
    dot.onpointerleave=dot.onblur=()=>report(active);
    dot.onclick=()=>chooseGene(g);
    dot.onkeydown=e=>{
      if(e.key==='Enter'||e.key===' '){e.preventDefault();chooseGene(g);svg.lastChild.focus({preventScroll:true});}
    };
  }
}
new ResizeObserver(requestDraw).observe(canvas);
new ResizeObserver(drawComparison).observe($('comparison'));
