"use strict";
const $ = (id) => document.getElementById(id);
// Rows are samples, columns follow the filtered and sorted list. The color
// domain stays fixed for a study and mode even when the list is filtered.
let matrixRows=[], cursor, selectedColumn=0;
const palette = Array.from({length:6},(_,i)=>{
  const hex=getComputedStyle(document.documentElement).getPropertyValue('--m'+i).trim();
  return hex.slice(1).match(/../g).map(pair=>parseInt(pair,16));
});
function colorAt(position) {
  const t=Math.sqrt(position)*(palette.length-1);
  const left=Math.min(palette.length-2,Math.floor(t));
  const rgb=palette[left].map((c,i)=>Math.round(c+(palette[left+1][i]-c)*(t-left)));
  return 'rgb('+rgb.join(',')+')';
}
function paintMatrix() {
  const matrix=$('matrix');
  matrix.replaceChildren();cursor=null;
  matrixRows=[];
  for(const {id,active,rows,other} of cohort()) {
    for(const [k,r] of rows.entries())if(r) {
      const side=other?'':k?'B':'A';
      matrixRows.push({id,active,side,r});
    }
  }
  const peak=Math.max(...matrixRows.flatMap(({r})=>keys(r.v).map(g=>value(r,g))));
  const max=Math.max(1,Math.ceil(peak));
  const legend=node('div','ramp');
  for(let i=0;i<24;i++) {
    const tile=node('span');tile.style.background=colorAt(i/23);legend.append(tile);
  }
  const units = s.bulk?'log₂(CPM + 1)':'Dubbelpositiva (%)';
  $('legend').replaceChildren(node('span','unitBadge',units),'0',legend,fmt(max));
  $('legend').title=units+' · Kvadratrotsskala, samma för hela urvalet';
  $('dimensions').textContent=matrixRows.length+' prov × '+visible.length+(s.bulk?' gener':' genpar');
  matrix.style.setProperty('--cols',visible.length);
  matrix.style.setProperty('--row-count',matrixRows.length);
  matrix.classList.toggle('isPair',same());
  matrix.classList.toggle('few',visible.length<10);
  for(const [y,{id,side,active,r}] of matrixRows.entries()) {
    const row=node('div','band'+(active?' selected':'')+(same()&&side==='B'?' second':''));
    const name=node('span','bandName');
    name.append(node('span','',same()?(side==='A'?id:''):shortId(id)),node('b',side.toLowerCase(),same()?side:''));
    name.title=id+(side?' · '+label(mode[side==='A'?0:1]):'');
    row.append(name);
    for(const [x,{g}] of visible.entries()) {
      const tile=node('span','tile');
      tile.dataset.x=x;tile.dataset.y=y;
      tile.style.backgroundColor=colorAt(value(r,g)/max);
      row.append(tile);
    }
    matrix.append(row);
  }
}
function inspect(x,y,focus=false) {
  if(cursor)cursor.classList.remove('cursor');
  cursor=$('matrix').children[y].children[x+1];
  cursor.classList.add('cursor');
  const {r,id,side}=matrixRows[y],g=visible[x].g;
  const sampleName=same()?id+' · '+side+' '+label(mode[side==='A'?0:1]):shortId(id);
  const count=s.bulk?' log₂(CPM + 1)':' % ('+fmt(r.v[g])+'/'+fmt(r.n)+')';
  $('readout').replaceChildren(node('b','',g),' · '+sampleName+' · '+decimal(value(r,g))+count);
  $('readout').title=$('readout').textContent;
  if(focus) cursor.scrollIntoView({block:'nearest',inline:'nearest'});
}
function markGene() {
  const matrix=$('matrix');
  selectedColumn=visible.findIndex(r=>r.g===gene);
  for(const row of matrix.children) {
    row.querySelector('.marked')?.classList.remove('marked');
    row.children[selectedColumn+1].classList.add('marked');
  }
  const y=matrixRows.findIndex(r=>r.active);
  inspect(selectedColumn,y);
  const container=$('matrixScroll');
  reveal(container,cursor,18);
  const box=cursor.getBoundingClientRect(),rect=container.getBoundingClientRect();
  if(box.left<rect.left+matrix.firstChild.firstChild.offsetWidth||box.right>rect.right)
    container.scrollLeft+=box.left-rect.left-rect.width/2;
}
function pickTile(tile) {
  const x=Number(tile.dataset.x),y=Number(tile.dataset.y);
  const {id,side}=matrixRows[y],g=visible[x].g;
  if(same() && $('a').value!==id) {
    $('a').value=id;
    gene=g;
    syncB();
  } else chooseGene(g);
  const row=matrixRows.findIndex(r=>r.id===id && r.side===side);
  inspect(selectedColumn,row,true);
}
$('matrix').onpointermove=e=>{
  if(e.target.matches('.tile') && e.target!==cursor) inspect(+e.target.dataset.x,+e.target.dataset.y);
};
$('matrix').onpointerleave=()=>{
  if(document.activeElement!==$('matrix') && cursor)inspect(selectedColumn,matrixRows.findIndex(r=>r.active));
};
$('matrix').onclick=e=>{if(e.target.matches('.tile'))pickTile(e.target);};
$('matrix').onkeydown=e=>{
  if(!cursor)return;
  if(['Enter',' '].includes(e.key)){e.preventDefault();pickTile(cursor);return;}
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!dir)return;
  e.preventDefault();
  const x=Math.min(visible.length-1,Math.max(0,+cursor.dataset.x+dir[0]));
  const y=Math.min(matrixRows.length-1,Math.max(0,+cursor.dataset.y+dir[1]));
  inspect(x,y,true);
};
function enlarge(on) {
  if(on) { zoomField(false); stopRotation(); }
  document.body.classList.toggle('large',on);
  $('expand').setAttribute('aria-pressed',on);
  $('expand').title=on?'Återställ matris (Esc)':'Förstora matris';
  $('expand').setAttribute('aria-label',$('expand').title);
  if(cursor)markGene();
}
$('expand').onclick=()=>enlarge(!document.body.classList.contains('large'));
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('modal').open&&document.body.classList.contains('large'))enlarge(false);
});
