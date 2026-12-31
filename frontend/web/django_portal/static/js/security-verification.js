/* The server enforces the cooldown. This countdown only makes it visible. */
document.querySelectorAll(".verification-resend").forEach((form) => {
  const seconds = Number(form.dataset.retrySeconds);
  if (!Number.isFinite(seconds) || seconds <= 0) return;
  const button = form.querySelector("button");
  const label = form.querySelector(".cooldown-label");
  const counter = form.querySelector(".cooldown-seconds");
  const deadline = Date.now() + seconds * 1000;
  function tick() {
    const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    counter.textContent = String(remaining);
    if (remaining === 0) {
      button.disabled = false;
      label.hidden = true;
      window.clearInterval(timer);
    }
  }
  const timer = window.setInterval(tick, 250);
  tick();
});
