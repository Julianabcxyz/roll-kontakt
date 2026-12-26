"use strict";

// Keep the underlying coordinates fixed when the selection or camera changes.
const canvas = $('scatter3d');
const ctx = canvas.getContext('2d');
// Resolve after a sample change so the A and B colors follow the specimen order.
function graphTheme() {
  const style = getComputedStyle(document.documentElement);
  const token = name => style.getPropertyValue('--' + name).trim();
  return {
    clusters: Array.from({length:7}, (_, i) => token('k' + (i+1))),
    samples: [token('a'),token('b'),token('muted-point')],
    hits: [token('gene'),token('muted-point')],
    grid: token('grid'), axis: token('axis'), dim: token('dim'),
    ink: token('ink'), surface: token('surface'), mono: token('mono'),
  };
}
let theme;
let field = [], projected = [], viewKey, map, coloring = 'cluster', highlight = null;
let yaw, pitch, zoom, animation, drag, frame;

function resetCamera() {
  stopRotation();
  yaw = map ? .2 : -.53; pitch = map ? .55 : .32; zoom = 1;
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
  theme = graphTheme();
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
  const names = !map ? ['A > B','B > A','A = B'] : coloring==='cluster' ? theme.clusters.map((_,i)=>'K'+(i+1)) :
    coloring==='sample' ? ['Prov A','Prov B','Övriga'] : ['Båda RNA','Övriga'];
  const colors = coloring==='cluster' ? theme.clusters : coloring==='gene' ? theme.hits : theme.samples;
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
// A constant camera distance and uniform scale preserve the embedding while rotating.
function projection(yaw,pitch) {
  const sy=Math.sin(yaw),cy=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);
  return (x,y,z)=>{
    const u=x*cy+z*sy,v=z*cy-x*sy,depth=v*cp+y*sp;
    const perspective=4.8/(4.8-depth);
    return [u*perspective,(v*sp-y*cp)*perspective,depth];
  };
}
function drawField() {
  frame = null;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h || !field.length) return;
  const pixelRatio = Math.min(2,window.devicePixelRatio || 1);
  if(canvas.width!==Math.round(w*pixelRatio)||canvas.height!==Math.round(h*pixelRatio)) {
    canvas.width=Math.round(w*pixelRatio); canvas.height=Math.round(h*pixelRatio);
  }
  ctx.setTransform(pixelRatio,0,0,pixelRatio,0,0);
  ctx.fillStyle=theme.surface;
  ctx.fillRect(0,0,w,h);
  const rotate=projection(yaw,pitch);
  const reserve=w>340?30:22;
  const scale=(map?Math.min((w-reserve)*.41,h*.505):Math.min((w-reserve)*.29,h*.278))*zoom;
  const cx=(w-reserve)/2, cy=h/2;
  function project(x,y,z) {
    const [u,v,depth]=rotate(x,y,z);
    return [cx+u*scale,cy+v*scale,depth];
  }
  function line(a,b,color) {
    ctx.beginPath();ctx.moveTo(...project(...a).slice(0,2));ctx.lineTo(...project(...b).slice(0,2));
    ctx.strokeStyle=color;ctx.lineWidth=.8;ctx.stroke();
  }
  const floor=map?-.85:-1;
  for(let i=-1;i<=1;i+=.25){
    line([i,floor,-1],[i,floor,1],theme.grid);
    line([-1,floor,i],[1,floor,i],theme.grid);
  }
  ctx.font='600 11px '+theme.mono;
  ctx.textAlign='center';ctx.textBaseline='middle';
  if (!map) {
    for(let i=0;i<3;i++) {
      const end=[-1,-1,-1];end[i]=1;
      line([-1,-1,-1],end,theme.axis);
      const [x,y]=project(...end);
      if(x>0 && x<w-30 && y>0 && y<h){
        ctx.fillStyle=[theme.samples[0],theme.samples[1],theme.ink][i];
        ctx.fillText(['A','B','Med'][i],Math.max(14,x),Math.max(9,Math.min(h-9,y+(i===1?-12:12))));
      }
    }
  }
  projected=field.map(p=>{
    const [x,y,z]=project(...p.xyz);
    const bright=highlight!==null ? p.bin===highlight : !map || coloring==='cluster' || (coloring==='sample'?p.bin!==2:p.detected);
    return {x,y,z,p,bright};
  }).sort((a,b)=>a.bright-b.bright || a.z-b.z);
  let marked;
  const size=Math.max(1.25,Math.min(3.1,Math.min(w,h)/215))*Math.sqrt(zoom);
  for(const point of projected) {
    const {x,y,z,p,bright}=point;
    if (x<0||x>w||y<0||y>h)continue;
    const hit=map && coloring==='gene' && bright && p.detected;
    ctx.globalAlpha=bright?(hit?1:Math.min(.97,.82+.15*z)):.32;
    ctx.fillStyle=bright?p.color:theme.samples[2];
    const radius=map?size*(hit?1.45:bright?1:.8)*(1+.19*z):4.3;
    ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);ctx.fill();
    if(hit){ctx.strokeStyle=theme.surface;ctx.lineWidth=.55;ctx.stroke();}
    if(p.g===gene)marked=point;
  }
  ctx.globalAlpha=1;
  if(marked){ctx.beginPath();ctx.arc(marked.x,marked.y,7,0,2*Math.PI);ctx.strokeStyle=theme.ink;ctx.lineWidth=1.5;ctx.stroke();}
  if(map) {
    // Orientation only. t-SNE coordinates have no physical units.
    const x=45,y=h-41;
    for(let i=0;i<3;i++) {
      const v=[0,0,0]; v[i]=1;
      const [u,t,d]=rotate(...v);
      const a=u*(1-d/4.8), b=t*(1-d/4.8);
      ctx.strokeStyle=theme.axis;ctx.lineWidth=1.25;
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+a*23,y+b*23);ctx.stroke();
      if(Math.hypot(a,b)>.32){
        ctx.fillStyle=theme.dim;
        ctx.fillText('t'+(i+1),x+a*34,y+b*34);
      }
    }
  }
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
  // The same transformation and domain on both axes keep the identity line meaningful.
  const peak=Math.max(.01,...visible.flatMap(({x,y})=>[x,y]));
  const divisions=w<280||h<158?3:4;
  const exponent=s.bulk?1:2;
  const rawStep=peak/(divisions**exponent);
  const base=10**Math.floor(Math.log10(rawStep));
  const step=base*([1,1.25,1.5,1.75,2,2.5,3,4,5,6,7,8,9,10].find(n=>base*n>=rawStep)??10);
  const ceiling=Math.min(s.bulk?Infinity:100,step*divisions**exponent);
  // On short screens put the X label at the end of its axis to save a row.
  const compact=h<145;
  const bottom=h-(compact?23:39),top=compact?10:13,left=53,right=w-(compact?(s.bulk?76:54):21);
  const ratio=n=>s.bulk?n/ceiling:Math.sqrt(n/ceiling);
  const X=x=>left+(right-left)*ratio(x),Y=y=>bottom-(bottom-top)*ratio(y);
  const unitLabel=s.bulk?(compact?'log₂':'log₂(CPM + 1)'):'%';
  const precision=ceiling<.2?4:ceiling<1?3:2;
  const tickLabel=n=>n.toLocaleString('sv-SE',{maximumFractionDigits:precision});
  $('scatterUnit').textContent=s.bulk?'log₂(CPM + 1)':'Dubbelpositiva (%) · √-skala';
  $('scatterUnit').title=s.bulk?'Linjär skala för log₂(CPM + 1)':'Kvadratrotsskala på båda axlarna. Avläsning i procent.';
  for(let i=0;i<=divisions;i++) {
    const n=ceiling*(i/divisions)**exponent;
    add('path',{d:'M'+X(n)+' '+top+'V'+bottom+'M'+left+' '+Y(n)+'H'+right,class:'gridline'});
    add('text',{x:X(n),y:bottom+16,'text-anchor':'middle'},tickLabel(n));
    add('text',{x:left-9,y:Y(n)+4,'text-anchor':'end'},tickLabel(n));
  }
  add('path',{d:'M'+left+' '+top+'V'+bottom+'H'+right,fill:'none',stroke:theme.axis});
  add('path',{d:'M'+left+' '+bottom+'L'+right+' '+top,class:'diagonal'});
  const yMid=(bottom+top)/2;
  add('text',{x:12,y:yMid,'text-anchor':'middle',transform:'rotate(-90 12 '+yMid+')',class:'b'},'B · '+unitLabel);
  add('text',{x:compact?w-3:(left+right)/2,y:h-(compact?7:5),'text-anchor':compact?'end':'middle',class:'a'},'A · '+unitLabel);
  const cursor=add('path',{stroke:theme.dim,'stroke-dasharray':'3 3','stroke-width':1,fill:'none','pointer-events':'none'});
  const active=visible.find(r=>r.g===gene);
  const describe=({g,x,y})=>g+' · A '+fmt(x)+unit()+' · B '+fmt(y)+unit();
  const report=r=>{
    $('scatterReadout').textContent=describe(r);
    const x=X(r.x),y=Y(r.y);
    cursor.setAttribute('d','M'+left+' '+y+'H'+x+'V'+bottom);
  };
  report(active);
  for(const r of [...visible.filter(r=>r!==active),active]) {
    const {g,x,y,d}=r;
    const dot=add('circle',{cx:X(x),cy:Y(y),r:r===active?5.6:w<330?3.4:4,fill:theme.samples[d>0?0:d<0?1:2],
      'data-gene':g,tabindex:0,role:'button','aria-label':describe(r),'aria-pressed':r===active});
    const select=()=>{
      if(map)coloring='gene';
      highlight=null;
      chooseGene(g);
    };
    dot.onpointerenter=dot.onfocus=()=>report(r);
    dot.onpointerleave=dot.onblur=()=>report(active);
    dot.onclick=select;
    dot.onkeydown=e=>{
      if(e.key==='Enter'||e.key===' '){e.preventDefault();select();svg.lastChild.focus({preventScroll:true});}
    };
  }
}
new ResizeObserver(requestDraw).observe(canvas);
new ResizeObserver(drawComparison).observe($('comparison'));
