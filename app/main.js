"use strict";

const fmt = (n) => n.toLocaleString("sv-SE", { maximumFractionDigits: 2 });
const decimal = n => n.toLocaleString('sv-SE', {minimumFractionDigits:2, maximumFractionDigits:2});
const sign = (n) => (n > 0 ? '+' : '') + decimal(n);
const keys = (x) => Object.keys(x || {});
const options = (el, entries, value) => {
  el.replaceChildren(...entries.map(([id, label]) => new Option(label, id)));
  if (entries.some(([id]) => id === value)) el.value = value;
};
let s,
  mode,
  gene = "EPCAM + CDH3",
  visible = [];
const adjacent = () => s.bulk || s.source === "GSE141526";
const label = (side) =>
  side === "T" ? "Tumör" : adjacent() ? "Intilliggande" : "Normal hud";
const same = () => mode === "NT" && s.paired && $("lock").checked;
const unit = () => (s.bulk ? "" : " %");
const value = (row, g) => (s.bulk ? row.v[g] : (100 * row.v[g]) / row.n);
const group = (k) => s.groups[mode[k]];
const selected = (k) => group(k)[$(k ? "b" : "a").value];
function changeStudy() {
  s = studies[$("study").value];
  $('study').title=s.title+' · '+s.source;
  document.querySelector('main').scrollTop=0;
  $("query").value = "";
  mode = null;
  $("source").textContent =
    s.source +
    " · " +
    (s.paired
      ? keys(s.groups.T).length + " matchade personer"
      : "Oparade prover");
  $("modes").replaceChildren();
  for (const m of ["NT", "TT", "NN"]) {
    const btn = document.createElement("button");
    const normal = adjacent() ? "Intilliggande" : "Normal hud";
    btn.textContent = {
      NT: normal + " / tumör",
      TT: "Tumör / tumör",
      NN: normal + " / " + normal.toLowerCase(),
    }[m];
    btn.dataset.mode = m;
    btn.prepend(node("span", "modeMark"));
    btn.disabled =
      !s.groups[m[0]] || keys(s.groups[m[1]]).length < (m === "NT" ? 1 : 2);
    btn.onclick = () => setMode(m);
    $("modes").append(btn);
  }
  setMode(s.groups.T ? "NT" : "NN");
}
function setMode(m) {
  const keep = mode?.[0] === m[0] ? $("a").value : null;
  mode = m;
  // Use two shades of the same tissue family when comparing like with like.
  document.documentElement.dataset.mode = m;
  document.documentElement.dataset.control = adjacent() ? 'adjacent' : 'normal';
  for (const b of $("modes").children)
    b.setAttribute("aria-pressed", b.dataset.mode === m);
  $("lock").disabled = !s.paired || mode !== "NT";
  $("lock").checked = !$("lock").disabled;
  options($("a"), samples(0), keep);
  syncB(true);
}
function shortId(id){return id.replace(/GSM\d+_/,'');}
function samples(k) {
  return Object.entries(group(k)).map(([id]) => [
    id,
    shortId(id) + " · " + label(mode[k]),
  ]);
}
function syncB(reset = false) {
  const a = $("a").value;
  const entries = samples(1).filter(([id]) =>
    same() ? id === a : (mode === "NT" && !s.paired) || id !== a,
  );
  options($("b"), entries, reset ? null : $("b").value);
  $("b").disabled = same();
  render();
}
function node(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = text;
  return el;
}
const fullScale = () => !s.bulk && $('range').getAttribute('aria-pressed') === 'true';
function reveal(parent, active, offset = 0) {
  if (!active) return;
  const edge = parent.getBoundingClientRect(), box = active.getBoundingClientRect();
  if (box.top < edge.top || box.bottom > edge.bottom) parent.scrollTop += box.top - edge.top - offset;
}
function render() {
  const a = selected(0), b = selected(1);
  const search = $('query').value.toUpperCase().replaceAll(' ', '');
  visible = keys(a.v).filter(g => g.replaceAll(' ', '').includes(search)).map(g => {
    const x = value(a,g), y = value(b,g);
    return {g,x,y,d:x-y};
  });
  visible.sort(({g,x,y,d},r) => ({
    name: g.localeCompare(r.g), a:r.x-x, b:r.y-y, diff:Math.abs(r.d)-Math.abs(d)
  })[$('order').value]);
  if (visible.length && !visible.some(r=>r.g===gene)) gene = visible[0].g;
  $('genes').textContent = visible.length + (s.bulk ? visible.length===1?' gen':' gener' : ' genpar');
  $('unit').textContent = s.bulk ? 'Gen · log₂' : 'Genpar · %';
  $('deltaLabel').textContent = s.bulk ? 'Δ log₂' : 'Δ pe';
  $('query').placeholder = s.bulk ? 'Sök gen' : 'Sök gen eller genpar';
  $('hits').hidden = !search;
  $('hits').textContent = visible.length + (visible.length===1?' träff':' träffar');
  $('rows').replaceChildren();
  $('save').disabled = !visible.length;
  $('method').disabled=!visible.length;
  if(!visible.length) $('prev').disabled=$('next').disabled=true;
  for (const {g,x,y,d} of visible) {
    const btn = node('button','row');
    btn.dataset.gene = g;
    const name = node('span','symbol');
    const [first,second] = g.split(' + ');
    name.append(first);
    if (second) name.append(node('span','plus','+'),second);
    btn.append(name,node('span','num',decimal(x)),node('span','num',decimal(y)),node('span','delta',sign(d)));
    btn.onclick = () => chooseGene(g,true);
    $('rows').append(btn);
  }
  $('rows').scrollTop = 0;
  $('empty').hidden = !!visible.length;
  document.querySelector('.detail').hidden = !visible.length;
  if (visible.length) { paintMatrix(); chooseGene(gene); } else { stopRotation(); $('footnote').textContent='Inga träffar'; }
}
function chooseGene(g, scroll=false) {
  gene=g;
  for(const btn of $('rows').children) {
    btn.setAttribute('aria-pressed',btn.dataset.gene===g);
    btn.tabIndex=btn.dataset.gene===g ? 0 : -1;
  }
  reveal($('rows'),$('rows').querySelector('[aria-pressed=true]'),48);
  $('prev').disabled=visible[0].g===gene;
  $('next').disabled=visible.at(-1).g===gene;
  $('selectionLabel').textContent=(s.bulk?'Gen':'Genpar')+' '+(visible.findIndex(row=>row.g===g)+1)+' av '+visible.length;
  $('focus').textContent=gene;
  $('tag').textContent=same()?'Parade prover':s.paired?'Olika personer':'Oparade prover';
  $('a').title=$('a').value+' · '+label(mode[0]);
  $('b').title=$('b').value+' · '+label(mode[1]);
  const {x,y,d}=visible.find(r=>r.g===gene);
  $('stats').replaceChildren();
  for(const [i,z] of [x,y,d].entries()) {
    const box=node('div',['a','b','difference'][i]);
    const unitLabel = i===2 ? (s.bulk?'Δ log₂':'procent\u00adenheter') : s.bulk?'log₂(CPM + 1)':fmt(selected(i).v[gene])+' av '+fmt(selected(i).n)+' celler';
    box.append(node('strong','',i===2?sign(z):decimal(z)+unit()),node('small','',unitLabel));
    $('stats').append(box);
  }
  plot(); markGene(); syncGraphs();
  const smallSample=!s.bulk && Math.min(selected(0).n,selected(1).n)<20;
  $('footnote').textContent=smallSample?'Färre än 20 celler i ett prov. Tolka försiktigt.':$('tag').textContent+'  ·  '+(s.bulk?'Hel vävnad':'Enskilda celler');
  $('footnote').title=s.note;
  $('method').textContent=smallSample?'Litet prov…':'Om urvalet…';
  if (scroll && document.querySelector('.inspector').getBoundingClientRect().top < document.querySelector('main').getBoundingClientRect().top)
    document.querySelector('main').scrollTop=0;
}
function cohort() {
  if (same()) return keys(group(0)).map(id=>({id,rows:[group(0)[id],group(1)[id]], active:id===$('a').value}));
  const data=[];
  for (const k of mode==='NT'?[0,1]:[0]) {
    for (const [id,row] of Object.entries(group(k))) {
      const side = mode==='NT'?k:Number(id===$('b').value);
      const active = id===$(side?'b':'a').value;
      const ref = mode==='NT'||active ? (side?'B':'A')+' · '+id : id;
      data.push({id:ref, rows:side?[null,row]:[row,null], active, other:mode!=='NT'&&!active});
    }
  }
  return data;
}
function plot() {
  const data=cohort().map(({id,rows,active,other})=>({id,active,other,points:rows.map(r=>r?value(r,gene):null)}));
  const peak=Math.max(...data.flatMap(r=>r.points));
  const step=[0.05,0.1,0.2,0.5,1,2,3,4,5,6,8,10,12,15,20].find(x=>x*5>=peak) || 20;
  const max=fullScale()?100:step*5;
  $('range').hidden=s.bulk;
  $('title').textContent=same()?'Matchade prover':'Fördelning per prov';
  $('scale').textContent=s.bulk?'log₂(CPM + 1)':'Dubbelpositiva (%)';
  const ticks=node('div','ticks');
  for(let i=0;i<=5;i++)ticks.append(node('span','',fmt(max*i/5)));
  const pair=same();
  $('axis').replaceChildren(node('span','',pair?'ID':'Prov'),ticks);
  if(pair) $('axis').append(node('span','a','A'),node('span','b','B'),node('span','',s.bulk?'Δ log₂':'Δ pe'));
  else $('axis').append(node('span','',s.bulk?'log₂':'Andel'));
  $('axis').parentElement.classList.toggle('paired',pair);
  $('chart').replaceChildren();
  for(const {id,active,other,points} of data) {
    const [u,v]=points;
    const row=node(pair?'button':'div','chartGrid plot'+(active?' active':'')+(other?' other':''));
    const name=node('span','pid',shortId(id)),track=node('div','track');
    name.title=id;
    if(pair) {
      const line=node('b');
      line.style.left=100*Math.min(u,v)/max+'%';
      line.style.width=100*Math.abs(u-v)/max+'%';
      track.append(line);
      row.setAttribute('aria-pressed',active);
      row.title='Välj '+id;
      row.onclick=()=>{ $('a').value=id;syncB();$('chart').querySelector('.active').focus({preventScroll:true}); };
    }
    for(const [i,z] of points.entries())if(z!==null) {
      const dot=node('i',i?'b':'a');
      dot.style.left=100*z/max+'%';
      dot.title=(i?'B':'A')+' · '+id+' · '+fmt(z)+unit();
      track.append(dot);
    }
    if(pair && Math.abs(u-v)/max<0.03) track.classList.add('close');
    row.append(name,track);
    if(pair)row.append(node('span','a',decimal(u)),node('span','b',decimal(v)),node('span','',sign(u-v)));
    else row.append(node('span','',decimal(u??v)+unit()));
    $('chart').append(row);
  }
  if(pair) {
    const diffs=data.map(({points:[a,b]})=>a-b).sort((a,b)=>a-b);
    const half=Math.floor(diffs.length/2),median=(diffs[half]+diffs.at(-1-half))/2;
    const aboveA=diffs.filter(x=>x>0).length, aboveB=diffs.filter(x=>x<0).length;
    const count = aboveA===aboveB ? 'A högre hos '+aboveA+', B högre hos '+aboveB :
      (aboveA>aboveB?'A':'B')+' högre hos '+Math.max(aboveA,aboveB)+' av '+data.length+' personer';
    $('summary').textContent='Median A − B '+sign(median)+(s.bulk?' log₂':' pe')+' · '+count;
  }else $('summary').textContent=mode==='NT'? 'A · '+label(mode[0])+'     B · '+label(mode[1])+'     Utan parning':'Grå punkter visar övriga prover i gruppen.';
  reveal($('chart'),$('chart').querySelector('.active'),32);
}
function stepGene(dir) {
  const next=visible[visible.findIndex(r=>r.g===gene)+dir];
  if(next)chooseGene(next.g);
}
$('range').onclick=()=>{ $('range').setAttribute('aria-pressed',!fullScale()); plot(); };
$('prev').onclick=()=>stepGene(-1);
$('next').onclick=()=>stepGene(1);
$('reset').onclick=()=>{ $('query').value='';render();$('query').focus(); };
$('rows').onkeydown=e=>{
  if(!['ArrowUp','ArrowDown'].includes(e.key))return;
  e.preventDefault();stepGene(e.key==='ArrowUp'?-1:1);
  $('rows').querySelector('[aria-pressed=true]').focus({preventScroll:true});
};
function show(title) {
  $("content").replaceChildren();
  if (title === "help")
    $("content").append($("manual").content.cloneNode(true));
  else if(title==='method') {
    $('content').append($('methodHelp').content.cloneNode(true));
    $('methodTitle').textContent=s.title+' · '+s.source;
    $('methodNote').textContent=s.note;
    $('methodDetails').textContent=s.bulk?'Varje värde är log₂(CPM + 1) för en gen i hela vävnadsprovet.':
      'Andelen dubbelpositiva celler avser celler där båda RNA-signalerna är över noll. Värdena beräknas på hela provet.'+
      (Math.min(selected(0).n,selected(1).n)<20?' Minst ett prov har färre än 20 celler. Tolka försiktigt.':'');
  } else {
    const h = document.createElement("h2");
    h.id="modalTitle"; h.textContent = "Datakällor";
    $("content").append(h);
    for (const [id, study] of Object.entries(studies)) {
      const p = document.createElement("p"),
        a = document.createElement("a");
      a.href = study.source.startsWith("GSE")
        ? "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=" + study.source
        : "https://doi.org/" + study.source;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = study.source;
      p.append(study.title + " · ", a);
      $("content").append(p);
    }
    const p = document.createElement("p");
    p.textContent =
      "Vissa urval överlappar. Summera inte mellan vyer. Studien GSE144236 saknar symbolen BEX3, så två genpar har uteslutits.";
    $("content").append(p);
  }
  $("modal").showModal();
}
$("save").onclick = () => {
  const data = [
    [
      "Studie",
      "Urval",
      "Prov_A",
      "Typ_A",
      "Prov_B",
      "Typ_B",
      "Parat",
      "Gen",
      "A",
      "B",
      "A_minus_B",
      "Enhet",
      "Antal_A",
      "Celler_A",
      "Antal_B",
      "Celler_B",
    ],
  ];
  for (const { g, x, y, d } of visible)
    data.push([
      s.source,
      s.title,
      $("a").value,
      label(mode[0]),
      $("b").value,
      label(mode[1]),
      same() ? "Ja" : "Nej",
      g,
      ...[x, y, d].map((z) => z.toFixed(6).replace(".", ",")),
      s.bulk ? "log2(CPM+1)" : "% / differens i pe",
      ...selectedCounts(g),
    ]);
  const csv = data
    .map((row) =>
      row.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(";"),
    )
    .join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }),
  );
  link.download = "RK-" + s.source.replaceAll("/", "-") + "-" + mode + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1500);
};
function selectedCounts(g) {
  return s.bulk
    ? ["", "", "", ""]
    : [0, 1].flatMap((i) => [selected(i).v[g], selected(i).n]);
}
$("study").onchange = changeStudy;
$("a").onchange = () => syncB();
$("lock").onchange = () => syncB(true);
$("b").onchange = $("order").onchange = render;
$("query").oninput = () => {
  document.querySelector('main').scrollTop=0;
  render();
};
$("query").onkeydown = e => {
  if (e.key==='Escape' && $('query').value) {e.preventDefault();$('reset').click();return;}
  if (!visible.length) return;
  if (['ArrowDown','ArrowUp'].includes(e.key)) {
    e.preventDefault();stepGene(e.key==='ArrowDown'?1:-1);
  } else if (e.key==='Enter') {
    e.preventDefault();$('query').blur();
    document.querySelector('main').scrollTop=0;
  }
};
$("help").onclick = () => show("help");
$("method").onclick = () => show("method");
$("sources").onclick = () => show("sources");
document.addEventListener("keydown", (e) => {
  if ($("modal").open || e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.key === "F1" || (e.key === "?" && e.target !== $("query"))) {
    e.preventDefault();
    show("help");
  }
  if (e.key === "/" && e.target !== $("query")) {
    e.preventDefault();
    $("query").focus();
  }
});
options(
  $("study"),
  Object.entries(studies).map(([id, r]) => [id, r.title]),
);
changeStudy();
