"use strict";

// Reuse the actions in the toolbar, including their disabled state and focus.
(() => {
  const popup=$('popup');
  const buttons=[...$('menus').querySelectorAll('button')];
  let current;
  const entries={
    file:()=>[['Datakällor…','sources'],['Exportera CSV…','save']],
    analysis:()=>[['Sök gen…','query','/'],['Föregående rad','prev'],['Nästa rad','next'],
      [same()?'Avmarkera samma person':'Välj samma person','lock'],['Om urvalet…','method']],
    view:()=>[['Alla diagram',()=>{zoomField(false);enlarge(false);document.querySelector('main').scrollTop=0;},'Esc'],
      ['Förstora 3D-vyn',()=>zoomField(true)],['Förstora matrisen',()=>enlarge(true)],
      ['Återställ kameran','fieldReset'],['Genlista',()=>{
        zoomField(false);enlarge(false);
        $('rows').querySelector('[aria-pressed=true]')?.focus();
      }]],
    help:()=>[['Snabbmanual…','help','F1'],['Om Roll & Kontakt…',()=>{
      const title=node('h2','','Roll & Kontakt 0.6');title.id='modalTitle';
      $('content').replaceChildren(title,node('p','','Lokal RNA-analys av publicerade forskningsdata från hudprover.'),
        node('p','','Programmet fungerar utan internet. Länkar till originalstudier kräver internet.'),
        node('p','','Endast forskning. Ej validerad för diagnos, prognos eller behandlingsval.'));
      $('modal').showModal();
    }]],
  };
  function close(restore=false) {
    if (!current) return;
    current.setAttribute('aria-expanded','false');
    if(restore)current.focus();
    popup.hidden=true;current=null;
  }
  function open(btn) {
    close();current=btn;
    current.setAttribute('aria-expanded','true');
    popup.replaceChildren();
    for(const [name,action,shortcut] of entries[btn.dataset.menu]()) {
      const item=node('button','',name);
      if(shortcut)item.append(node('span','',shortcut));
      item.disabled=typeof action==='string'?$(action).disabled||$(action).hidden:
        btn.dataset.menu==='view'&&!visible.length;
      item.onclick=()=>{
        close(true);
        if(typeof action==='function')action();
        else if(action==='query')$('query').focus();
        else $(action).click();
      };
      popup.append(item);
    }
    popup.hidden=false;
    popup.style.left=Math.max(0,Math.min(btn.offsetLeft,innerWidth-popup.offsetWidth-4))+'px';
  }
  for(const btn of buttons) {
    btn.onclick=()=>btn===current?close():open(btn);
    btn.onpointerenter=e=>{if(e.pointerType==='mouse'&&current&&current!==btn)open(btn);};
  }
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('#menus,#popup'))close();});
  document.addEventListener('focusin',e=>{if(!e.target.closest('#menus,#popup'))close();});
  document.addEventListener('keydown',e=>{
    if($('modal').open)return;
    if(e.altKey&&!e.ctrlKey&&!e.metaKey) {
      const btn=buttons.find(b=>b.querySelector('u').textContent.toLowerCase()===e.key.toLowerCase());
      if(btn){e.preventDefault();btn.focus();open(btn);}
      return;
    }
    if(!current)return;
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close(true);return;}
    const items=[...popup.querySelectorAll('button:enabled')];
    if(['ArrowDown','ArrowUp'].includes(e.key)&&items.length){
      e.preventDefault();
      const i=items.indexOf(document.activeElement),delta=e.key==='ArrowDown'?1:-1;
      items[i===-1?(delta===1?0:items.length-1):(i+delta+items.length)%items.length].focus();
    } else if(['ArrowRight','ArrowLeft'].includes(e.key)) {
      e.preventDefault();
      const btn=buttons[(buttons.indexOf(current)+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length];
      btn.focus();open(btn);
    } else if(e.key==='Tab')close(true);
  },true);
  window.addEventListener('resize',()=>close());
})();
