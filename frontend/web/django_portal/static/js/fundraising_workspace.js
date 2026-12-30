(() => {
  'use strict';
  const root = document.querySelector('#fundraising-root');
  if (!root) return;
  const csrf = document.querySelector('#fundraising-csrf input').value;
  const base = root.dataset.api;
  const role = root.dataset.role;
  let busy = false, records = {}, selected = {}, pending = new Map();
  let previewUrls = [];
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = String(text);
    if (cls) n.className = cls;
    return n;
  };
  const status = el('div', '', 'fund-status mb-2');
  status.setAttribute('role', 'status');
  const grid = el('div', undefined, 'fund-grid');
  root.replaceChildren(status, grid);
  function uuid() {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
    const s = Array.from(bytes, x => x.toString(16).padStart(2, '0')).join('');
    return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-');
  }
  async function api(path, body, keyed = false) {
    let signature;
    if (keyed) {
      signature = path + JSON.stringify(body);
      if (!pending.has(signature)) pending.set(signature, uuid());
      body = {...body, request_key: pending.get(signature)};
    }
    const res = await fetch(base + path, {
      method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin',
      redirect: 'error', cache: 'no-store',
      headers: {'Accept':'application/json', ...(body === undefined ? {} : {
        'Content-Type':'application/json','X-CSRFToken':csrf})},
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    let data;
    try { data = await res.json(); } catch (_) { throw Error('Server returned an invalid response. Sign in again if needed.'); }
    if (!res.ok) throw Error(res.status >= 500 ? 'Service unavailable. Retry the same request.' :
      (typeof data.detail === 'string' ? data.detail : JSON.stringify(data)));
    if (signature) pending.delete(signature);
    return data;
  }
  function lock(value) {
    busy = value; root.setAttribute('aria-busy', String(value));
    root.querySelectorAll('button').forEach(b => { b.disabled = value || b.dataset.blocked === 'true'; });
    root.querySelectorAll('input,select').forEach(i => { i.disabled = value; });
  }
  function button(parent, label, fn, blocked = false) {
    const b = el('button', label, 'btn btn-cg-primary btn-sm');
    b.type = 'button'; b.dataset.blocked = String(blocked); b.disabled = busy || blocked;
    b.addEventListener('click', async () => {
      if (busy) return;
      lock(true); status.textContent = 'Working…';
      try { await fn(); status.textContent = 'Completed.'; }
      catch (e) { status.textContent = e.message || 'Request failed.'; }
      finally { lock(false); }
    });
    parent.append(b); return b;
  }
  function field(parent, name, type='text', value='') {
    const label=el('label', name), i=el('input', undefined, 'form-control');
    i.type=type; i.value=value;
    label.append(i); parent.append(label); return i;
  }
  function check(parent, name) {
    const l=el('label'), i=el('input'); i.type='checkbox'; l.append(i, ' '+name); parent.append(l); return i;
  }
  function select(parent, name, list, key) {
    const l=el('label', name), s=el('select', undefined,'form-select');
    s.append(el('option','Choose…')); s.options[0].value='';
    for (const [v,t] of list) { const o=el('option',t); o.value=v; s.append(o); }
    if (key && list.some(([v])=>String(v)===String(selected[key]))) s.value=selected[key];
    if (key) s.addEventListener('change',()=>{selected[key]=s.value;});
    l.append(s); parent.append(l); return s;
  }
  function value(i) { if (!i.value.trim()) throw Error('Complete the required fields.'); return i.value.trim(); }
  function id(i) { const v=value(i); if(!/^\d+$/.test(v)) throw Error('Choose a record.'); return v; }
  function card(title) {
    const c=el('section',undefined,'cg-card fund-card'); c.append(el('h2',title)); grid.append(c);
    return c;
  }
  function output(parent, data) {
    let box=parent.querySelector('.fund-output');
    if (!box) { box=el('div',undefined,'fund-output'); box.setAttribute('aria-live','polite'); parent.append(box); }
    box.replaceChildren();
    function render(node,obj) {
      if (obj === null) { node.append(el('span','Not measured / unavailable')); return; }
      if (typeof obj !== 'object') { node.append(el('span',obj)); return; }
      if (Array.isArray(obj)) {
        const ul=el('ul'); obj.forEach(v=>{const li=el('li');render(li,v);ul.append(li);});node.append(ul);return;
      }
      const dl=el('dl');
      Object.entries(obj).forEach(([k,v])=>{
        if (k==='posters') {
          const dd=el('dd',undefined,'poster-grid');
          for(const [lang,svg] of Object.entries(v)){
            const u=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));previewUrls.push(u);
            const img=el('img');img.alt=lang+' draft poster';img.src=u;dd.append(img);
          } dl.append(el('dt','Poster previews'),dd);return;
        }
        const dd=el('dd');render(dd,v);dl.append(el('dt',k.replaceAll('_',' ')),dd);
      });node.append(dl);
    }
    render(box,data);
  }
  const items=(key,fn)=>(records[key]||[]).map(r=>[r.id,fn(r)]);
  async function refresh() {
    records = await api('workspace/');
  }
  async function update(key, result, c) {
    if (key) selected[key]=result.id ?? result.gap_id;
    output(c, result);
    try { await refresh(); } catch (_) { throw Error('Saved successfully, but list refresh failed. Use Refresh workspace.'); }
    officer(); output(document.getElementById(c.id), result);
  }
  function officer() {
    previewUrls.forEach(URL.revokeObjectURL);previewUrls=[];grid.replaceChildren();
    const budget=card('A1 · Authorized monthly budget');budget.id='fund-budget';
    const bm=field(budget,'Budget month','month'), ba=field(budget,'Authorized amount (PKR)','number');
    ba.min='0';ba.step='0.01';
    budget.append(el('p','Changing the shared subsidy budget affects existing gap validity and is subject to committed usage checks.','small text-muted'));
    const bc=check(budget,'I explicitly authorize this monthly subsidy budget.');
    output(budget,{authorized_budgets:records.budgets});
    button(budget,'Authorize budget',async()=>{
      if(!bc.checked)throw Error('Confirm budget authorization.');
      if(!window.confirm('Apply this authorized budget to the NGO?'))return;
      await update(null,await api('budgets/',{month:value(bm)+'-01',amount:value(ba),confirmed:true}),budget);
    });
    let c=card('A1 · Verify funding need'); c.id='fund-a1';
    const month=field(c,'Month (first day)','month'), amount=field(c,'Verified amount (PKR)','number');
    amount.min='0';amount.step='0.01';
    const evidence=field(c,'Financial evidence reference'), confirm=check(c,'I verified the financial evidence.');
    output(c,{authorized_budgets:records.budgets,notice:'An existing authorized monthly budget is required.'});
    button(c,'Record verified need',async()=>{if(!confirm.checked)throw Error('Confirm financial verification.');
      await update('need',await api('needs/',{month:value(month)+'-01',amount:value(amount),evidence_reference:value(evidence),confirmed:true},true),c);
    });
    const needs=select(c,'Verified need',items('needs',r=>r.month+' · PKR '+r.amount+' (#'+r.id+')'),'need');
    button(c,'Calculate funding gap',async()=>update('gap',await api('needs/'+id(needs)+'/gap/',{}),c));
    const a2=card('A2 · Campaign planning');a2.id='fund-a2';
    const gap=select(a2,'Funding gap',items('gaps',r=>'#'+r.id+' · PKR '+r.shortfall),'gap');
    button(a2,'Inspect gap',async()=>output(a2,await api('gaps/'+id(gap)+'/')));
    button(a2,'Generate campaign draft',async()=>update('campaign',await api('gaps/'+id(gap)+'/campaigns/',{},true),a2));
    const a3=card('A3 · Content and media');a3.id='fund-a3';
    const campaign=select(a3,'Campaign',items('campaigns',r=>'#'+r.id+' · PKR '+r.target_amount),'campaign');
    button(a3,'View draft',async()=>output(a3,await api('campaigns/'+id(campaign)+'/')));
    button(a3,'Generate new media version',async()=>update('asset',await api('campaigns/'+id(campaign)+'/assets/',{},true),a3));
    const asset=select(a3,'Asset version',items('assets',r=>'#'+r.id+' · Campaign '+r.campaign_id+' v'+r.version),'asset');
    button(a3,'Preview media',async()=>output(a3,await api('assets/'+id(asset)+'/')));
    const agent=card('AI agent · Video drafts'); agent.id='fund-agent';
    agent.append(el('p','The scheduled NGO agent creates private English and Urdu video drafts. These videos are not approved by the existing poster review.','small text-muted'));
    const agentResults=el('div'); agent.append(agentResults);
    button(agent,'Refresh agent runs',async()=>{
      const data=await api('agent/runs/');
      agentResults.replaceChildren();
      if (!(data.runs||[]).length) agentResults.append(el('p','No runs yet. Start the scoped agent worker.'));
      for (const run of data.runs||[]) {
        const section=el('section',undefined,'mt-3');
        section.append(el('h3','Run #'+run.id+' · '+run.stage),el('p','Gap #'+run.gap_id+' · Attempts: '+run.attempts));
        if(run.last_error) section.append(el('p','Stopped: '+run.last_error));
        if(run.stage==='awaiting_review') {
          section.append(el('p','Unapproved draft · '+run.manifest_digest));
          for (const lang of ['en','ur']) {
            const source=base+'agent/runs/'+encodeURIComponent(run.id)+'/'+lang;
            const video=el('video'); video.controls=true; video.preload='none'; video.style.maxWidth='100%'; video.style.maxHeight='360px';
            video.src=source+'.mp4'; video.setAttribute('aria-label',lang==='en'?'English draft video':'Urdu draft video');
            const link=el('a',lang==='en'?'English subtitles':'Urdu subtitles'); link.href=source+'.srt'; link.download=lang+'.srt';
            section.append(el('h4',lang==='en'?'English':'Urdu'),video,link);
          }
        }
        agentResults.append(section);
      }
    });
    const social=card('Video approval and social engagement');social.id='fund-social';
    social.append(el('p','Video approval is separate from poster approval. Sandbox never posts publicly; live requires a configured Page and an explicit live decision.','small text-muted'));
    const run=field(social,'Agent run ID','number');run.min='1';
    const lang=select(social,'Video language',[['en','English'],['ur','Urdu']]);
    const mode=select(social,'Publication mode',[['sandbox','Sandbox (no external posting)'],['live','Live Facebook Page']]);mode.value='sandbox';
    const when=field(social,'Scheduled date/time (local)','datetime-local');
    const videoReason=field(social,'Rejection reason (required if rejecting)');
    const confirmVideo=check(social,'I reviewed the exact video, caption, destination, Page and schedule shown.');
    let videoReview=null;
    const previewBox=el('div');social.append(previewBox);
    [run,lang,mode,when].forEach(node=>node.addEventListener('change',()=>{videoReview=null;confirmVideo.checked=false;previewBox.replaceChildren();}));
    button(social,'Load exact video package',async()=>{
      confirmVideo.checked=false;videoReview=null;previewBox.replaceChildren();
      const selectedTime=new Date(value(when));if(!Number.isFinite(selectedTime.getTime()))throw Error('Choose a scheduled time.');
      const query=new URLSearchParams({language:value(lang),mode:value(mode),scheduled_for:selectedTime.toISOString()});
      videoReview=await api('social/runs/'+id(run)+'/review/?'+query.toString());
      const player=el('video');player.controls=true;player.preload='none';player.style.maxWidth='100%';player.style.maxHeight='360px';
      player.src=base+'agent/runs/'+encodeURIComponent(videoReview.run_id)+'/'+videoReview.language+'.mp4';
      previewBox.append(player,el('p',videoReview.caption),el('p','Page: '+videoReview.page_id),el('p','Mode: '+videoReview.mode+' · Scheduled: '+videoReview.scheduled_for),el('p','Package hash: '+videoReview.package_digest));
    });
    async function decisionVideo(decision){
      if(!videoReview||!confirmVideo.checked)throw Error('Review and confirm the exact package first.');
      if(!window.confirm(decision==='approved'?'Queue this exact '+videoReview.mode+' video publication?':'Reject this video package?'))return;
      const r=await api('social/runs/'+videoReview.run_id+'/review/',{language:videoReview.language,mode:videoReview.mode,scheduled_for:videoReview.scheduled_for,expected_digest:videoReview.package_digest,decision,confirmed:true,reason:videoReason.value.trim()});
      output(social,r);videoReview=null;confirmVideo.checked=false;
    }
    button(social,'Approve and queue',()=>decisionVideo('approved'));
    button(social,'Reject video',()=>decisionVideo('rejected'));
    button(social,'Refresh social status',async()=>output(social,{...(await api('social/publications/')),...(await api('social/exchanges/'))}));
    const publication=field(social,'Publication ID','number');publication.min='1';
    button(social,'Cancel queued publication',async()=>{if(window.confirm('Cancel this queued publication?'))output(social,await api('social/publications/'+id(publication)+'/cancel/',{}));});
    const channel=select(social,'Synthetic inbound channel',[['comment','Comment'],['messenger','Messenger']]);channel.value='comment';
    const event=field(social,'Synthetic event ID','text'),viewer=field(social,'Synthetic viewer ID','text'),message=field(social,'Synthetic message','text','How can I donate?');
    button(social,'Simulate viewer message',async()=>output(social,await api('social/publications/'+id(publication)+'/simulate/',{channel:value(channel),event_id:value(event),viewer_id:value(viewer),message:value(message)})));
    const evaluation=card('Campaign evaluation and improvement');
    evaluation.append(el('p','Sandbox observations are separate from live outcomes. Views require authorized read-only insights; a donation inquiry is not a settled donation. Recommendations always require human review.','small text-muted'));
    const evalRun=field(evaluation,'Agent run ID','number');evalRun.min='1';
    const evalMode=select(evaluation,'Evidence mode',[['sandbox','Sandbox'],['live','Live']]);evalMode.value='sandbox';
    const evalUrl=()=> 'social/runs/'+id(evalRun)+'/evaluation/';
    button(evaluation,'View results and snapshots',async()=>output(evaluation,await api(evalUrl()+'?mode='+evalMode.value)));
    button(evaluation,'Save evaluation snapshot',async()=>output(evaluation,await api(evalUrl(),{mode:evalMode.value},true)));
    const receiptPub=field(evaluation,'Confirmed live publication ID','number');receiptPub.min='1';
    const evalReference=field(evaluation,'Opaque finance receipt reference (no personal data)');
    const evalAmount=field(evaluation,'Settled amount in PKR');
    const evalReceived=field(evaluation,'Settlement date','date');
    const evalSettled=check(evaluation,'I independently checked the settled receipt and its campaign link. This records evidence only, not a payment.');
    button(evaluation,'Record officer-attested finance evidence',async()=>{
      if(!evalSettled.checked)throw Error('Confirm the independent settlement check.');
      output(evaluation,await api('social/publications/'+id(receiptPub)+'/donation-evidence/',{reference:value(evalReference),amount:value(evalAmount),received_at:value(evalReceived),confirmed_settled:true}));
      evalSettled.checked=false;evalReference.value='';evalAmount.value='';
    });

    const a4=card('A4 · Human review');a4.id='fund-a4';
    const reviewAsset=select(a4,'Asset',items('assets',r=>'#'+r.id+' · Campaign '+r.campaign_id+' v'+r.version),'asset');
    let reviewed=null;
    const decision=select(a4,'Decision',[['approved','Approve'],['rejected','Reject']]);
    const reason=field(a4,'Reason (required for rejection)'), agreed=check(a4,'I reviewed the exact media and content shown.');
    reviewAsset.addEventListener('change',()=>{reviewed=null;agreed.checked=false;});
    button(a4,'Load exact review version',async()=>{
      reviewed=null;agreed.checked=false;const v=id(reviewAsset);
      const media=await api('assets/'+v+'/'), review=await api('assets/'+v+'/review/');
      if(media.content_digest!==review.content_digest)throw Error('Version changed. Reload.');
      reviewed=review;output(a4,{review,media:media.payload});
    });
    button(a4,'Submit decision',async()=>{
      if(!reviewed||String(reviewed.asset_id)!==id(reviewAsset)||!agreed.checked)throw Error('Load and review the exact version first.');
      const result=await api('assets/'+id(reviewAsset)+'/review/',{expected_digest:reviewed.content_digest,decision:value(decision),reason:reason.value.trim()});
      await update('approval',{...result,id:result.approval_id},a4);
    });
    const a5=card('A5 · Sandbox publication');a5.id='fund-a5';
    const approvals=items('approvals',r=>'#'+r.id+' · Asset '+r.asset_id+' · '+r.decision);
    const approval=select(a5,'Approval',approvals,'approval');
    const platform=select(a5,'Platform',[['facebook','Facebook'],['instagram','Instagram'],['tiktok','TikTok']]);
    const date=field(a5,'Scheduled time (local)','datetime-local');
    button(a5,'Preview approved export',async()=>output(a5,await api('approvals/'+id(approval)+'/export/')));
    button(a5,'Download approved export',async()=>{
      const data=await api('approvals/'+id(approval)+'/export/');
      const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
      const a=el('a');a.href=url;a.download='caregrid-approved-'+id(approval)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
    button(a5,'Schedule simulation',async()=>{
      const exportData=await api('approvals/'+id(approval)+'/export/');
      await update('job',await api('approvals/'+id(approval)+'/publications/',{expected_digest:exportData.content_digest,platform:value(platform),scheduled_for:new Date(value(date)).toISOString()},true),a5);
    });
    const job=select(a5,'Publication job',items('jobs',r=>'#'+r.id+' · '+r.platform+' · '+r.status),'job');
    button(a5,'Check job status',async()=>output(a5,await api('publications/'+id(job)+'/')));
    const a6=card('A6 · Approve donor FAQs');a6.id='fund-a6';
    const faq=select(a6,'Approved campaign',approvals,'approval');
    let faqData=null;const faqConfirm=check(a6,'I approve these exact bilingual FAQ answers.');
    faq.addEventListener('change',()=>{faqData=null;faqConfirm.checked=false;});
    button(a6,'Preview bilingual FAQs',async()=>{faqConfirm.checked=false;faqData=await api('approvals/'+id(faq)+'/faqs/');output(a6,faqData);});
    button(a6,'Enable donor assistant',async()=>{
      if(!faqData||String(faqData.approval_id)!==id(faq)||!faqConfirm.checked)throw Error('Review and confirm FAQ answers first.');
      output(a6,await api('approvals/'+id(faq)+'/faqs/',{expected_digest:faqData.content_digest,confirmed:true}));
    });
    const a7=card('A7 · Campaign analytics');a7.id='fund-a7';
    const metric=select(a7,'Campaign',items('campaigns',r=>'#'+r.id+' · PKR '+r.target_amount),'campaign');
    const duration=field(a7,'Manual draft duration (milliseconds)','number'), ref=field(a7,'Manual timing evidence reference');
    const attested=check(a7,'I attest to this observed manual timing.');
    button(a7,'Record manual baseline',async()=>{
      if(!attested.checked)throw Error('Confirm manual timing evidence.');
      output(a7,await api('campaigns/'+id(metric)+'/baseline/',{duration_ms:Number(value(duration)),evidence_reference:value(ref),confirmed:true}));
    });
    button(a7,'View analytics',async()=>output(a7,await api('campaigns/'+id(metric)+'/analytics/')));
    button(a7,'Save observation snapshot',async()=>output(a7,await api('campaigns/'+id(metric)+'/analytics/',{},true)));
    button(a7,'Future recommendations',async()=>output(a7,await api('recommendations/')));
  }
  async function donor() {
    grid.replaceChildren(); const c=card('Approved campaign questions');
    const data=await api('donor/campaigns/'); const rows=data.campaigns||[];
    if(!rows.length){c.append(el('p','No current approved campaign FAQs are available.'));return;}
    const campaign=select(c,'Campaign',rows.map(r=>[r.approval_id,'Approved campaign #'+r.approval_id]));
    const language=select(c,'Language',[['en','English'],['ur','اردو']]);language.value='en';
    const question=field(c,'Question (do not enter private information)');question.maxLength=500;
    const choices=select(c,'Suggested questions',[]);
    function populate(){choices.replaceChildren(el('option','Choose a question'));choices.options[0].value='';
      const row=rows.find(r=>String(r.approval_id)===campaign.value);
      Object.values(row?.questions||{}).forEach(q=>{const o=el('option',q[language.value]);o.value=q[language.value];choices.append(o);});
      question.value='';question.dir=language.value==='ur'?'rtl':'ltr';
    }
    campaign.addEventListener('change',populate);language.addEventListener('change',populate);
    choices.addEventListener('change',()=>{question.value=choices.value;});
    button(c,'Ask',async()=>{output(c,await api('approvals/'+id(campaign)+'/ask/',{question:value(question),language:value(language)},true));question.value='';});
  }
  const reload=el('div',undefined,'mb-3');root.insertBefore(reload,grid);
  button(reload,'Refresh workspace',async()=>{if(role==='ngo'){await refresh();officer();}else await donor();});
  reload.querySelector('button').click();
})();
