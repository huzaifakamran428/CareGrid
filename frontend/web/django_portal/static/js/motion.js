(() => {
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 if(reduce.matches) return;
 const targets='.plan-pair article,.donor-strip,.service-bar,#process li,.hero h1,.hero .intro,.hero .actions,.hero .label,.cg-login-form input,.cg-login-form select,.cg-live-nav-link,#live-forms>*,#live-nav>*,#live-list>*,.hero>*,.cards>*,.split>*,.goals>*,.block>h2,details,.join,.cg-login-form>*,.cg-login-form form>div,#stage>*,.cg-section-heading,.cg-section-nav>*,.cg-card,.card,.list-group-item,tbody tr:nth-child(-n+8),.cg-workspace-brand,#cg-module-content>*,.cg-studio';
 const seen=new WeakSet();
 const observer=new IntersectionObserver(entries=>{
   let index=0;
   for(const {target,isIntersecting} of entries){
     if(!isIntersecting)continue;
     observer.unobserve(target);
     target.style.setProperty('--lag',Math.min(index++,6)*42+'ms');
     target.classList.add('cg-enter');
   }
 },{rootMargin:'45px'});
 function watch(el){
   if(el.nodeType!==1)return;
   function add(item){if(!seen.has(item)){seen.add(item);observer.observe(item)}}
   if(el.matches(targets))add(el);
   el.querySelectorAll(targets).forEach(add);
 }
 watch(document.body);
 new MutationObserver(records=>records.forEach(r=>r.addedNodes.forEach(watch)))
 .observe(document.body,{subtree:true,childList:true});
})();

// Static vector paths move together on composited layers.
(() => {
 const reduced = matchMedia('(prefers-reduced-motion:reduce)');
 const sky = document.createElement('div');
 sky.className='cg-sky';
 sky.setAttribute('aria-hidden','true');
 (document.querySelector('.cg-cover')||document.body).prepend(sky);
 for(let j=0;j<3;j++){
   const strands=Array.from({length:24},(_,i)=>
    '<path d="M-60 '+(320+i*7)+' C370 '+(-220+i*14)+' 950 '+(780-i*17)+' 1660 '+(105+i*14)+'"/>').join('');
   const lights=Array.from({length:25},(_,i)=>'<circle cx="'+(i*223%1600)+'" cy="'+((i*479+j*93)%550)+'" r="'+(i%6===0?3:1.2)+'"/>').join('');
   sky.insertAdjacentHTML('beforeend','<svg viewBox="0 0 1600 560" preserveAspectRatio="none"><g fill="none" stroke="currentColor" stroke-opacity=".21">'+strands+'</g><g fill="currentColor">'+lights+'</g></svg>');
 }
 if(document.querySelector('.cg-cover')){
   const backdrop=sky.cloneNode(true);
   backdrop.classList.add('lower-sky');
   document.body.prepend(backdrop);
   document.querySelector('.membership-band')?.prepend(sky.cloneNode(true));
 }
 const back=document.querySelector('[data-care-back]');
 if(back && document.referrer){
   const prev=new URL(document.referrer);
   if(prev.origin===location.origin && !['/login/','/logout/',location.pathname].includes(prev.pathname)) back.href=prev.href;
 }
 const pause=document.createElement('button');
 pause.type='button';pause.className='cg-pause';
 document.body.append(pause);
 let stopped=false;
 try{stopped=localStorage.getItem('cg-pause')==='yes'}catch{}
 function sync(){
   document.documentElement.classList.toggle('cg-paused',stopped||document.hidden);
   pause.setAttribute('aria-pressed',String(stopped));
   pause.title=stopped?'Resume animations':'Pause animations';
   pause.setAttribute('aria-label',pause.title);
 }
 pause.onclick=()=>{stopped=!stopped;sync();try{localStorage.setItem('cg-pause',stopped?'yes':'no')}catch{}};
 document.addEventListener('visibilitychange',sync); sync();
 const track=document.createElement('div');track.className='cg-track';document.body.append(track);
 function progress(){track.style.transform=`scaleX(${scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)})`}
 progress();addEventListener('scroll',progress,{passive:true});
 document.querySelectorAll('.cards article,.hero figure').forEach(el=>{
  const photo=el.querySelector('img');
  el.addEventListener('pointermove',e=>{
   if(stopped||reduced.matches||e.pointerType!=='mouse')return;
   const r=el.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
   if(photo)photo.style.transform=`rotateX(${(y/r.height-.5)*-7}deg) rotateY(${(x/r.width-.5)*8}deg)`;
   else{el.style.setProperty('--px',x+'px');el.style.setProperty('--py',y+'px')}
  });
  el.onpointerleave=()=>{if(photo)photo.style.transform=''};
 });
 document.addEventListener('pointerdown',e=>{
  if(stopped||reduced.matches||!e.target.closest('button:not(:disabled),.btn,.cg-studio,.outline'))return;
  for(let i=0;i<7;i++){
   const dot=document.createElement('i'),angle=i*2*Math.PI/7;
   dot.className='cg-spark';dot.style.left=e.clientX+'px';dot.style.top=e.clientY+'px';
   dot.style.background=['#1fb892','#f1ad3a','#22b6cb','#7d90d9'][i%4];
   document.body.append(dot);
   dot.animate([{opacity:.95,transform:'scale(.5)'},{opacity:0,transform:`translate(${Math.cos(angle)*38}px,${Math.sin(angle)*38}px) scale(1.2)`}],{duration:430,easing:'ease-out'}).onfinish=()=>dot.remove()
  }
 });
})();

window.careDelivery = host=>{
  if(!host)return;
    document.querySelector('.food-run')?.remove();
    if(!matchMedia('(prefers-reduced-motion:reduce)').matches&&!document.documentElement.classList.contains('cg-paused')){
      const road=document.createElement('div');road.className='food-run';
      road.setAttribute('aria-hidden','true');
      road.innerHTML='<span><svg viewBox="0 0 84 48"><path stroke="#7bbfae" stroke-linecap="round" stroke-width="3" d="M4 14h10M1 23h9M7 32h6"/><rect x="17" y="5" width="40" height="32" rx="6" fill="#057a69"/><path d="M57 15h12l11 12v10H57z" fill="#ffbe50"/><path d="M61 18h6l7 9H61z" fill="#fff"/><path fill="#fff" d="M37 30 26 19q0-10 11-5 11-5 11 5z"/><g stroke="#073b38" stroke-width="4" fill="#fff"><circle cx="29" cy="38" r="6"/><circle cx="68" cy="38" r="6"/></g></svg></span>';
      host.prepend(road);
      setTimeout(()=>road.remove(),2450);
    }
};
window.careDelivery(document.querySelector('[data-delivery]'));
const deliveryTitle=document.getElementById('cg-section-title');
if(deliveryTitle){
 const checkDelivery=()=>{
   if(/food|meal|pickup|collection requests/i.test(deliveryTitle.textContent))
     window.careDelivery(document.querySelector('#cg-module-content'));
 };
 new MutationObserver(checkDelivery).observe(deliveryTitle,{subtree:true,characterData:true,childList:true});
 checkDelivery();
}
