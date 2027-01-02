/* Same-origin API, session authentication and CSRF. Never insert server content as HTML. */
(() => {
  const base = '/api/mobile/v1/workflows/';
  const byId = id => document.getElementById(id);
  const nav = byId('live-nav');
  const fixedModule = byId('live-panel').dataset.liveModule;
  let current = '', serial = 0, busy = false;
  const error = message => { byId('live-error').textContent = message || ''; byId('live-error').hidden = !message; };
  const elem = (tag, text, cls) => { const x = document.createElement(tag); if (text != null) x.textContent = text; if (cls) x.className = cls; return x; };
  const csrf = () => document.querySelector('input[name=csrfmiddlewaretoken]')?.value;
  async function request(path, options) {
    const res = await fetch(base + path, {credentials:'same-origin', ...options});
    let data;
    try { data = await res.json(); } catch { throw Error('Unexpected server response. Sign in again if needed.'); }
    if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data));
    return data;
  }
  function makeForm(spec, id) {
    const box = elem('form',null,'border rounded-3 p-3 mt-3');
    if (spec.fields.length && spec.label !== byId('live-title').textContent) box.append(elem('h3',spec.label,'h6 fw-bold'));
    const hidden = (name, value) => { const x=elem('input'); x.type='hidden';x.name=name;x.value=value;box.append(x); };
    hidden('action',spec.action); if (id != null) hidden('record_id',id);
    if (current === 'food' && spec.action === 'create') {
      // Generate once per form; retain the value if a response is lost.
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
      const hex = Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('');
      hidden('request_key', [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-'));
    }
    for (const f of spec.fields) {
      if (f.kind === 'hidden') { hidden(f.name, f.value); continue; }
      const label=elem('label',f.label,'form-label d-block mt-2'); let input;
      if(f.kind==='select') {
        input=elem('select');input.append(new Option('Select…',''));
        for(const o of f.options) input.append(new Option(o.label,o.value));
      } else {
        input=elem('input');
        input.type=({file:'file',number:'number',datetime:'datetime-local',password:'password',email:'email'})[f.kind]||'text';
        if(f.kind==='number') input.step=(current==='food' && f.name==='quantity')?'1':'any';
        if(f.kind==='file') input.accept='.pdf,.png,.jpg,.jpeg';
      }
      input.className='form-control'; input.name=f.name; input.required=f.required;
      if (f.value != null) input.value = f.kind === 'datetime' && f.value
        ? new Date(Date.parse(f.value) + (current === 'food' ? 5 * 3600000 : 0)).toISOString().slice(0,19) : f.value;
      if (f.kind === 'datetime') input.step = '1';
      input.dataset.kind=f.kind; label.append(input);box.append(label);
    }
    const submit=elem('button',spec.label,'btn btn-cg-primary mt-3');submit.type='submit';box.append(submit);
    box.addEventListener('submit',async e=>{
      e.preventDefault(); if(busy)return;
      const selected=current, data=new FormData(box);
      // Food uses Pakistan time regardless of the device timezone.
      for(const input of box.querySelectorAll('[data-kind=datetime]')) {
        if(input.value) data.set(input.name, input.value + (selected === 'food' ? '+05:00' : 'Z'));
      }
      busy=true;submit.disabled=true;error('');
      try { await request(selected+'/',{method:'POST',headers:{'X-CSRFToken':csrf()},body:data}); if(current===selected) await load(selected); }
      catch(e) { error(e.message); }
      finally { busy=false;submit.disabled=false; }
    });
    return box;
  }
  const icons={food:'truck',notifications:'bell',donations:'gift',feedback:'chat-heart',audit:'clock-history',assistant:'chat-dots',lab:'clipboard2-pulse',pharmacy:'capsule'};
  for(const button of nav?.querySelectorAll('[data-module]')||[]){
    const icon=elem('i',null,'bi bi-'+(icons[button.dataset.module]||'grid'));
    icon.setAttribute('aria-hidden','true');button.prepend(icon);
  }
  async function load(module) {
    if(module==='food')window.careDelivery?.(byId('live-description').parentElement);
    else document.querySelector('.food-run')?.remove();
    if(!module)return;
    current=module;
    const seq=++serial;error('');
    for(const button of nav?.querySelectorAll('button') || []) button.setAttribute('aria-pressed',String(button.dataset.module===module));
    byId('live-list').replaceChildren(elem('p','Loading records…'));
    byId('live-forms').replaceChildren();
    try {
      const assignment = module === 'food' && /^#assignment-\d+$/.test(location.hash)
        ? '?assignment=' + location.hash.slice(12) : '';
      const result=await request(module+'/' + assignment);
      if(seq!==serial)return;
      const heading = byId('live-title');
      heading.textContent = fixedModule ? ({
        food: 'Food redistribution', notifications: 'Your inbox', donations: 'Donation pledges',
        feedback: 'Provider ratings', audit: 'Recent activity', assistant: 'Ask a question'
      }[module] || result.title) : result.title;
      const description = byId('live-description');
      description.textContent=result.description;
      description.hidden=!result.description;
      byId('live-forms').replaceChildren(...result.forms.map(s=>makeForm(s)));
      const cards=result.records.map((r,index)=>{
        const card=elem('section',null,'cg-card p-4');
        card.append(elem('h3',r.title,'h5 fw-bold'));
        const dl=elem('dl',null,'row small mb-3');
        for(const [k,v] of Object.entries(r.details)){dl.append(elem('dt',k,'col-sm-4'),elem('dd',v,'col-sm-8'));}
        card.append(dl);
        if(module === 'food') card.id = r.anchor || ('offer-' + r.id);
        if(module === 'notifications' && r.link) {
          const link = elem('a',r.link_label || 'View pickup window','btn btn-cg-primary');
          link.href = r.link;
          card.append(link);
        }
        if(['food','notifications'].includes(module) && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
          card.animate([{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],
            {duration:320,delay:Math.min(index,6)*40,easing:'cubic-bezier(.2,.7,.2,1)',fill:'backwards'});
        }
        if(r.download){ const a=elem('a','Download document','btn btn-sm btn-cg-outline mb-3');a.href=base+module+'/'+encodeURIComponent(r.id)+'/download/';card.append(a); }
        for(const action of r.actions) card.append(makeForm(action,r.id));
        return card;
      });
      byId('live-list').replaceChildren(...(cards.length?cards:[elem('p','No records yet.','cg-card text-muted p-4 text-center')]));
      if(module === 'food' && /^#(?:offer|assignment)-\d+$/.test(location.hash)) {
        const offer = byId(location.hash.slice(1));
        if (offer) {
          offer.tabIndex = -1;
          offer.focus({preventScroll:true});
          offer.scrollIntoView({block:'center'});
        }
      }
    } catch(e) {if(seq===serial){error(e.message);byId('live-list').replaceChildren();}}
  }
  nav?.addEventListener('click',e=>{const b=e.target.closest('[data-module]');if(b&&!busy)load(b.dataset.module);});
  byId('live-refresh').onclick=()=>{if(!busy)load(current);};
  if (fixedModule) { load(fixedModule); return; }
  if (!nav) return;
  const requested=new URLSearchParams(location.search).get('module');
  const first=[...nav.querySelectorAll('[data-module]')].find(b=>b.dataset.module===requested)||nav.querySelector('[data-module]');
  if(first)load(first.dataset.module);
})();
