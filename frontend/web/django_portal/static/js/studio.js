'use strict';
const tools = [
 ['Fundraising Agent','AI Agents','Choose a tool to review applications, allocate assistance or prepare a campaign.','M3 10v5h4l12 5V4L7 10H3ZM7 15l2 6h3l-2-5M22 10v4'],
 ['Verification AI','Review an application','Compare submitted records and resolve flags before a human decision.','M12 2l9 4v6q-1 7-9 10Q4 19 3 12V6ZM8 12l3 3 5-6'],
 ['Resource Allocation','Plan fair assistance','Explore budget changes while protecting existing commitments.','M4 20V9h4v11ZM10 20V3h4v17ZM16 20V12h4v8Z'],
 ['Prescription OCR','Prescription reader','Preview a local file and explore a sample OCR result for pharmacy review.','M5 3h14v18H5ZM9 8h6M9 12h6M9 16h3'],
 ['Ask CareGrid','How can we help?','Explore answers linked to the CareGrid requirements. No medical advice.','M3 4h18v13H9l-6 4ZM7 9h10M7 13h6']
];
const $=s=>document.querySelector(s);
const safe=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const box=(s,w=false)=>`<div class="box ${w?'warn':''}">${s}</div>`;
const btn=(id,label,enabled=true)=>`<button class="primary" data-act="${id}" ${enabled?'':'disabled'}>${label}</button>`;
const bar=n=>`<div class="track"><div style="width:${n}%"></div></div>`;
const card=(tag,title,body)=>`<article><small>${tag}</small><h2>${title}</h2>${body}</article>`;
const role=document.body.dataset.studio;
const allowed=role==='ngo-admin'?[0,1,2,4]:role==='pharmacy'?[3]:[];
let tab=allowed[0], state, timer;
const reset=()=>{
 if(state?.url) URL.revokeObjectURL(state.url);
 state={urdu:false,approved:false,scheduled:'',donor:false,log:[],resolved:false,budget:60,plan:false,scan:false,chat:[]};
};
reset();
function message(text){
 $('#status').textContent=text;
 clearTimeout(timer);
 timer=setTimeout(()=>$('#status').textContent='',3200);
}
function overview(){
 return tools.map(([label,title,lead,path],i)=>!allowed.includes(i)?'':`<button class="agent-card" data-tab="${i}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg><b>${label}</b><span>${i===0?'Review the funding gap, bilingual videos, approvals and responses.':lead}</span><strong>Open →</strong></button>`).join('');
}
function verification(){
 const s=state;
 return card('BENEFICIARY REVIEW','Application evidence',
 box('<b>Identity · 98% match</b><br>Application and ID both end in 4182.')+
 box('<b>Income conflict</b><br>PKR 18,000 declared · PKR 21,000 on payslip. Second page missing.',true)+
 box('<b>Possible duplicate · 72% similarity</b><br>Another household shares a contact number. Names differ. A shared phone can explain the match.',true)+
 box('A cropped stamp needs inspection. This flag does not prove tampering.')+
 btn('resolve',s.resolved?'Evidence reviewed':'Compare follow-up evidence',!s.resolved)+
 (s.resolved?box('Original stamp visible · Separate household confirmed · PKR 3,000 one-time bonus on page two.'):''))+
 card('NGO REVIEWER','Manual decision',`<label>Reviewer note<textarea id="reason" placeholder="Explain the decision" maxlength="200"></textarea></label>
 <div class="row">${btn('accept','Approve',s.resolved&&!s.closed)}${btn('more','Request evidence',!s.closed)}${btn('reject','Decline',!s.closed)}</div>
 <small>DECISION HISTORY</small>${s.log.map(x=>box(safe(x))).join('')||box('Awaiting review. Resolve flagged evidence before approval.')}`);
}
function allocation(){
 const s=state, free=s.budget-20,a=Math.min(free,30),b=Math.min(free-a,25),gap=55-a-b;
 return card('BUDGET SCENARIO','Available funds',
 `<div class="metric">PKR ${free},000 free</div>
 <p>Total PKR ${s.budget},000 · PKR 20,000 already committed and protected.</p>
 <div class="row">${[40,60,75].map(n=>`<button data-act="b${n}" aria-pressed="${n===s.budget}">${n}k</button>`).join('')}</div>
 <small>PRIORITY ORDER · PKR</small>
 ${box(`<b>01 · Medicine support · ${a}k / 30k</b>${bar(a/30*100)}Urgent medicine · 5 dependants · Low verified income · No recent aid`)}
 ${box(`<b>02 · Lab support · ${b}k / 25k</b>${bar(b/25*100)}Lab support · 2 dependants · Prior aid this month`)}
 Third request · Verification pending · Excluded`)+
 card('NGO REVIEWER','Fairness review',
 box('Both requests fit the healthcare earmark. Urgency takes priority. '+(b===0?'Lab support receives no support. Escalate the uncovered case.':'Both households receive assistance.'))+
 box(gap?`PKR ${gap},000 short. Recommend a separate healthcare appeal.`:'Full coverage. No shortfall.',gap>0)+
 `<p>Budget changes reset approval. No funds are moved.</p>${btn('plan',s.plan?'Plan approved':'Approve plan',!s.plan)}${s.plan?box('Reviewer · Approved at '+s.plan):''}`);
}
function prescription(){
 const s=state;
 return card('PHARMACY','Prescription intake',
 `<label>Choose a fictional image or PDF · 5 MB max<input id="file" type="file" accept="image/png,image/jpeg,application/pdf"></label>
 ${s.url?box(safe(s.file.name))+(s.file.type.startsWith('image')?`<img class="preview" alt="Selected document" src="${s.url}">`:''):`<div class="rx-sheet ${s.scan?'reading':''}"><small>CAREGRID DEMO CLINIC &nbsp; / &nbsp; RX-105</small><strong>℞</strong><b>Medicine A</b><br>Quantity &nbsp; <span aria-label="unclear">•••</span><hr><small>FICTIONAL SAMPLE</small></div>`}
 <div class="row">${btn('scan','Show sample OCR') }${s.url?btn('remove','Remove file'):''}</div>`)+
 card('PHARMACY VIEW','Extraction preview',
 (s.scan?box('<b>RX-105 · Sample only</b><br>Medicine A · 96% confidence<br>Quantity unclear · Manual review required')+btn("flag",s.flagged?"Marked for review":"Flag for manual review",!s.flagged):'<p>Run the sample to preview extracted fields.</p>')+
 '<p>Fixed example independent of the selected file. No diagnosis or dosage advice.</p>'+
 (s.url?`<a class="button" download="${safe(s.file.name)}" href="${s.url}">Download local copy</a>`:''));
}
function chat(){
 return card('SERVICE GUIDE','Platform assistant',
 `<div class="row">${['Prescription OCR','Donations','Verification'].map(x=>`<button data-topic="${x}">${x}</button>`).join('')}</div>
 <form id="ask"><label>Your question<input id="query" required maxlength="180" placeholder="How do I upload a prescription?"></label><button class="primary">Ask CareGrid</button></form>`)+
 card('SAMPLE ANSWERS','Conversation',state.chat.map(([q,a])=>box('<b>'+safe(q)+'</b><p>'+a+'</p>')).join('')||'Choose a topic or enter a question.');
}
function answer(q){
 const a=/dose|diagnos|treat|symptom|should i take/i.test(q)?'Please ask a qualified healthcare professional.':
 /prescription|upload|pharmacy/i.test(q)?'Use the prescription screen to select a document and review it before submission. You can replace or remove it.<br><b>CareGrid · Prescription guide</b>':
 /donat|sponsor/i.test(q)?'Check the verified campaign gap and use the approved donation channel.<br><b>CareGrid · Donations guide</b>':
 /verif|eligib/i.test(q)?'NGO staff compare your application with supporting evidence and make the final decision.<br><b>CareGrid · Application review</b>':
 'No matching source in this preview. Contact your NGO for help.';
 state.query='';state.chat.unshift([q,a]);
}
function render(){
 const back=document.querySelector('header a.button');
 back.href=tab!==0&&role==='ngo-admin'?'/studio/':'/account/';
 $('h1').textContent=tools[tab][1];
 $('#lead').textContent=tools[tab][2];
 $('nav').hidden=tab===0||role==='pharmacy';
 $('nav').innerHTML=$('nav').hidden?'':tools.map(([label,,,path],i)=>!allowed.includes(i)?'':`<button data-tab="${i}" aria-pressed="${tab===i}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>${label}</button>`).join('');
 $('#stage').classList.toggle('agent-grid',tab===0);
 $('#stage').innerHTML=[overview,verification,allocation,prescription,chat][tab]();
 for(const field of document.querySelectorAll('#channel,#date,#reason,#query')){
   if(state[field.id]!=null)field.value=state[field.id];
 }
}
document.addEventListener('input',event=>{
 if(event.target.matches('#channel,#date,#reason,#query'))state[event.target.id]=event.target.value;
});
document.addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button||button.form)return;
 const {act,topic}=button.dataset,s=state;
 const time=new Date().toLocaleTimeString();
 if(button.id==='reset'){reset();message('Demo reset')}
 else if(allowed.includes(Number(button.dataset.tab))){
   if(button.dataset.tab==='0'){location.href='/studio/?agent=fundraising';return}
   tab=Number(button.dataset.tab);
 }
 else if(topic)answer(topic);
 else if(act==='resolve'){s.resolved=true;s.log.unshift(time+' · Follow-up checked')}
 else if(['accept','more','reject'].includes(act)){
  const note=$('#reason').value.trim();
  if(!note)return message('Add a reviewer note first.');
  s.log.unshift(time+' · Reviewer · '+button.textContent+' — '+note);
  s.reason='';s.closed=act!=='more';
 }
 else if(act==='plan')s.plan=time;
 else if(act?.startsWith('b')){s.budget=Number(act.slice(1));s.plan=false}
 else if(act==='scan')s.scan=true;
 else if(act==='flag')s.flagged=true;
 else if(act==='remove'){URL.revokeObjectURL(s.url);s.url=s.file=null;s.scan=false;s.flagged=false}
 else return;
 render();
 if(button.dataset.tab!=null)$('nav [aria-pressed=true]').focus({preventScroll:true});
});
document.addEventListener('submit',e=>{
 if(e.target.id!=='ask')return;
 e.preventDefault();
 const q=$('#query').value.trim();
 if(q){answer(q);render();$('#query').focus({preventScroll:true})}
});
document.addEventListener('change',e=>{
 if(e.target.id!=='file')return;
 const f=e.target.files[0];
 if(!f)return;
 if(f.size>5242880||!['image/png','image/jpeg','application/pdf'].includes(f.type)){e.target.value='';return message('Choose a PNG, JPEG or PDF up to 5 MB.')}
 if(state.url)URL.revokeObjectURL(state.url);
 state.file=f;state.url=URL.createObjectURL(f);state.scan=false;state.flagged=false;render();
});
render();


