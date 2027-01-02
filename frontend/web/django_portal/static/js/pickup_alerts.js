/* Keep the caseworker's form intact when a listing arrives. */
(() => {
  const seen = new Set();
  const storageKey = 'caregrid.pickup.seen';
  try {
    for (const id of JSON.parse(sessionStorage.getItem(storageKey) || '[]')) seen.add(id);
  } catch { /* Private browsing can disable storage. */ }
  const panel = document.createElement('div');
  panel.className = 'position-fixed bottom-0 start-0 p-3';
  panel.style.cssText = 'z-index:1050;max-width:min(28rem,100vw);max-height:55vh;overflow-y:auto';
  panel.setAttribute('aria-live', 'polite');
  document.body.append(panel);

  function showAlert(latest) {
    const box = document.createElement('div');
    box.className = 'cg-card mb-2 p-3 shadow';
    const close = document.createElement('button');
    close.className = 'btn-close float-end';
    close.setAttribute('aria-label', 'Dismiss pickup alert');
    close.onclick = () => box.remove();
    const title = document.createElement('strong');
    title.textContent = 'New food listing';
    const detail = document.createElement('p');
    detail.className = 'small my-2 text-break';
    detail.textContent = latest.title;
    const link = document.createElement('a');
    link.className = 'btn btn-cg-primary btn-sm';
    link.href = latest.link;
    if (new URLSearchParams(location.search).get('section') === 'food') {
      link.onclick = event => { event.preventDefault(); location.hash = link.hash; location.reload(); };
    }
    link.textContent = 'View pickup window';
    box.append(close, title, detail, link);
    panel.append(box);
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      box.animate([{transform:'translateY(12px)',opacity:0},{transform:'none',opacity:1}],
        {duration:300,easing:'ease-out'});
    }
    setTimeout(() => box.remove(), 15000);
  }

  async function poll() {
    try {
      if (document.hidden) return;
      const response = await fetch('/api/mobile/v1/workflows/notifications/', {cache:'no-store'});
      if (!response.ok) return;
      const {records} = await response.json();
      const incoming = records.filter(r => r.link && r.details.Status === 'Unread' && !seen.has(r.id));
      for (const item of incoming) {
        seen.add(item.id);
        if (new URL(item.link, location.href).hash !== location.hash) showAlert(item);
      }
      if (incoming.length) {
        try {
          sessionStorage.setItem(storageKey, JSON.stringify([...seen].slice(-100)));
        } catch { /* Keep the in-memory set. */ }
      }
    } catch {
      // A temporary network outage must not interrupt daily need entry.
    } finally {
      setTimeout(poll, 12000);
    }
  }
  poll();
})();
