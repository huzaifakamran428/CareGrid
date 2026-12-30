(() => {
 const toggle=document.getElementById('careToggle'),panel=document.getElementById('careChat');
 const messages=document.getElementById('careMessages'),form=document.getElementById('careAsk'),input=form.querySelector('input');
 function open(show){
  panel.hidden=!show;toggle.setAttribute('aria-expanded',String(show));
  (show?input:toggle).focus({preventScroll:true});
 }
 toggle.onclick=()=>open(panel.hidden);
 panel.querySelector('.chat-head button').onclick=()=>open(false);
 document.addEventListener('keydown',e=>{if(!panel.hidden&&e.key==='Escape')open(false)});
 const answers=[
 [/dose|symptom|treat|diagnos|pain|take medicine/i,'Please ask a qualified healthcare professional. I can only help with platform steps.','#faq','Service FAQ'],
 [/sponsor|donat|fund/i,'Choose your NGO and submit the Sponsor form. Verify your email when you sign in. Use the official donation workflow to review the amount.','/login/?signup=1&role=sponsor','Sign up as a sponsor'],
 [/medicine|prescription|pharmacy|lab/i,'Use your beneficiary account to share a prescription or book a lab test. Check the approved subsidy and your share first.','#services','Medicine and lab support'],
 [/food|meal|khana/i,'Contact your NGO with the number of portions and your pickup time. The NGO checks verified requests against available food.','#services','Food assistance'],
 [/eligib|beneficiar|digital id|apply|register|signup|sign up/i,'Choose Beneficiary and your NGO. Provide identity, photo and utility documents. The NGO reviews eligibility before assistance.','#process','Application steps'],
 [/login|sign in|password|otp/i,'Use your account email and password, then enter the verification code. In this local demo the code appears in the Django terminal.','/login/','Open sign in'],
 [/ngo|partner/i,'Select NGO on the registration form. Membership Admin reviews the application and assigns an administrator.','/login/?signup=1','Registration'],
 ];
 function add(text,mine=false){
  const bubble=document.createElement('p');bubble.textContent=text;
  if(mine)bubble.className='mine';
  messages.append(bubble);messages.scrollTop=messages.scrollHeight;return bubble;
 }
 function answer(q){
  if(!q.trim())return;
  add(q,true);input.value='';
  const [,text,url,label]=answers.find(([re])=>re.test(q))||[null,'I could not match that question. Please check the FAQ or ask your NGO.','#faq','Common questions'];
  const bubble=add('•••');
  setTimeout(()=>{
   bubble.textContent=text;
   const link=document.createElement('a');link.href=url;link.textContent=label+' ↗';link.onclick=()=>open(false);bubble.append(link);
   messages.scrollTop=messages.scrollHeight;
  },360);
 }
 form.onsubmit=e=>{e.preventDefault();answer(input.value)};
 panel.querySelectorAll('#topics button').forEach(b=>b.onclick=()=>answer(b.textContent));
})();
