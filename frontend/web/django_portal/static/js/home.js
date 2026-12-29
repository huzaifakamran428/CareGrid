const menu = document.querySelector('#menu');
const toggle = document.querySelector('[aria-controls="menu"]');
const narrow = matchMedia('(max-width:960px)');
document.documentElement.classList.add('js');
function setOpen(open) {
  menu.classList.toggle('open', open);
  toggle.setAttribute('aria-expanded', String(open));
}
function resizeMenu() {
  toggle.hidden = !narrow.matches;
  setOpen(false);
}
resizeMenu();
narrow.addEventListener('change', resizeMenu);
toggle.onclick = () => setOpen(!menu.classList.contains('open'));
document.addEventListener('click', event => {
  if (!toggle.contains(event.target)) setOpen(false);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.classList.contains('open')) {
    setOpen(false);
    toggle.focus();
  }
});
function updateLocation() {
  const hash = location.hash || '#top';
  for (const link of menu.querySelectorAll('a')) {
    if (link.hash === hash) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  if (hash === '#eligibility') document.querySelector(hash).open = true;
}
window.addEventListener('hashchange', updateLocation);
updateLocation();
