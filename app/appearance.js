'use strict';
(() => {
  const root=document.documentElement, control=el('appearance');
  let pending=Promise.resolve();
  function apply(theme){
    const light=theme==='light';
    root.dataset.theme=light?'light':'dark';
    control.title=light?'切换到深色':'切换到浅色';
    control.setAttribute('aria-label',control.title);
    if(pip?.document&&!pip.closed)pip.document.documentElement.dataset.theme=root.dataset.theme;
  }
  apply(root.dataset.theme);
  control.addEventListener('click',()=>{
    apply(root.dataset.theme==='light'?'dark':'light');
    const theme=root.dataset.theme;
    if(served)pending=pending.then(()=>localCall('/appearance',{theme})).catch(()=>{
      set('tip','已切换外观，本次选择未能写入本机。');
    });
  });

  // Native controls retain their default focus, click and key handling.
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  const running=new WeakMap();
  function spring(node,frames,duration){
    if(!node||motion.matches||!node.animate)return;
    running.get(node)?.cancel();
    running.set(node,node.animate(frames,{duration,easing:'cubic-bezier(.18,.76,.32,1)'}));
  }
  window.lyraInteractions=doc=>{
    doc.addEventListener('click',event=>{
      const node=event.target.closest?.('button,summary,input[type=checkbox]');
      if(!node||node.disabled||motion.matches)return;
      const wide=node.matches('summary,#bankButton,.views button,.chips button');
      spring(node,[{scale:wide?'.982':'.956'},{scale:wide?'1.003':'1.012',offset:.57},{scale:'1'}],235);
    },true);
    doc.addEventListener('toggle',event=>{
      const box=event.target;
      if(!box.open||box.tagName!=='DETAILS')return;
      for(const child of box.children)if(child.tagName!=='SUMMARY'&&!child.hidden){
        spring(child,[{opacity:.25,translate:'0 -4px'},{opacity:1,translate:'0 0'}],190);
      }
    },true);
  };
  window.lyraInteractions(document);
})();
