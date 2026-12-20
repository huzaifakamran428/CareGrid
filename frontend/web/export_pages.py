"""Export the five CareGrid web demo roles to a public static site.

Run from the repository root: python frontend/web/export_pages.py _site /CareGrid/
Uses a fresh temporary SQLite database, never a local project's data.
"""
import os
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

WEB = Path(__file__).resolve().parent
DJANGO = WEB / "django_portal"
OUT = Path(sys.argv[1]).resolve()
BASE = "/" + sys.argv[2].strip("/") + "/" if sys.argv[2].strip("/") else "/"
if OUT == WEB or OUT.exists():
    raise SystemExit("Choose a new output directory; existing files will not be overwritten.")
OUT.mkdir(parents=True)
sys.path.insert(0, str(DJANGO))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "caregrid_project.settings")

import django
from django.conf import settings

PAGES = {
    "admin": ("System Admin", "admin@caregrid.org", "Admin@123", "user_management"),
    "membership": ("Membership Admin", "membership@caregrid.example", "Member@123", "membership_dashboard"),
    "ngo": ("NGO", "kamran@alkhidmat-lhr.org", "Ngo@123", "ngo_dashboard"),
    "pharmacy": ("Pharmacy", "pharmacy@medpluscare.org", "Pharm@123", "pharmacy_portal"),
    "lab": ("Laboratory", "lab@chughtai-care.org", "Lab@123", "lab_portal"),
}

SCRIPT = """
<script>
document.addEventListener('submit', function(e) {
  if (e.target.closest('#cg-native-content')) {
    e.preventDefault();
    alert('This operation requires the local Django server. No information was submitted.');
  }
}, true);
</script>
"""

def paths(html):
    # Pages hosted under the repository subpath, not at the domain root.
    html = re.sub(r'((?:src|href)=["\x27])/?static/', lambda m: m[1] + BASE + 'static/', html)
    html = re.sub(r'((?:src|href)=["\x27])/preview-files/', lambda m: m[1] + BASE + 'preview-files/', html)
    html = re.sub(r'((?:href)=["\x27])/(?:login|logout)/', lambda m: m[1] + BASE, html)
    return html

def write_page(name, html):
    if '{%' in html or '{{ request.' in html:
        raise RuntimeError(f"Unrendered Django template: {name}")
    (OUT / name).write_text(html, encoding="utf-8")

with tempfile.TemporaryDirectory(prefix="caregrid-pages-") as temp:
    settings.DATABASES["default"]["NAME"] = str(Path(temp) / "demo.sqlite3")
    settings.STATIC_URL = BASE + "static/"
    django.setup()
    from django.core.management import call_command
    from django.test import Client
    from django.urls import reverse
    from modules.auth_module.preview_views import PREVIEWS

    call_command("migrate", verbosity=0, interactive=False)
    for role, (label, email, password, target) in PAGES.items():
        client = Client()
        response = client.post(reverse("web_login"), {"username": email, "password": password})
        if response.status_code != 302:
            raise RuntimeError(f"Demo login failed for {role}: {response.status_code}")
        response = client.get(reverse(target))
        if response.status_code != 200:
            raise RuntimeError(f"Export failed for {role}: {response.status_code}")
        html = paths(response.content.decode())
        # Static snapshots do not have a secure POST endpoint. Remove native
        # form destinations, prevent submitting data, and remove CSRF tokens.
        html = re.sub(r'<input[^>]+name=["\x27]csrfmiddlewaretoken["\x27][^>]*>', '', html)
        html = re.sub(r'(<form\b[^>]*?)\saction=["\x27][^"\x27]*["\x27]', r'\1 action="#"', html, flags=re.I)
        # A browser session is a navigation convenience, never authorization.
        guard = '<script>try{if(sessionStorage.getItem("caregrid.pages.role")!==' + json.dumps(role) + '){location.replace(' + json.dumps(BASE) + ');}}catch(e){location.replace(' + json.dumps(BASE) + ');}</script>'
        html = html.replace("</head>", guard + "</head>", 1)
        html = html.replace("</body>", SCRIPT + '<script src="' + BASE + 'static/js/pages-signout.js"></script></body>')
        write_page(role + ".html", html)

    # Preserve the original Django sign-in layout and demo-account picker.
    # The static demo never sends credentials to a server.
    html = paths(Client().get(reverse("web_login")).content.decode())
    html = re.sub(r'<input[^>]+name=["\x27]csrfmiddlewaretoken["\x27][^>]*>', '', html)
    html = re.sub(r'<form\b[^>]*>', '<form id="cg-pages-login" method="post" action="#" autocomplete="off">', html, count=1)
    html = html.replace('name="username" ', '').replace('name="password" ', '')
    html = html.replace('autocomplete="username"', 'autocomplete="off"').replace('autocomplete="current-password"', 'autocomplete="off"')
    html = html.replace('placeholder="name@organization.org"', 'placeholder="Choose a demo account below"')
    html = html.replace('type="submit" class="btn btn-cg-primary', 'type="submit" disabled id="cg-pages-submit" class="btn btn-cg-primary', 1)
    html = html.replace('Keep me signed in on this device', 'Keep this demo session in this tab')
    html = html.replace('id="rememberMe" checked', 'id="rememberMe" checked disabled')
    html = html.replace('Enter your assigned web account credentials', 'Enter a fictional demo account or select one below. Never enter a real password.')
    html = html.replace('Sign in once with your assigned credentials. CareGrid automatically routes you to your authorized workspace', 'Try a public demo account. CareGrid routes you to its corresponding sample workspace')
    html = html.replace('Automatic Role Detection via Credentials', 'Demo role detection via sample credentials')
    html = html.replace('Forgot password?</a>', 'Demo accounts below</a>').replace('href="#" class="small text-decoration-none fw-semibold"', 'href="#cg-demo-accounts" class="small text-decoration-none fw-semibold"')
    html = html.replace('<details class="mt-4">', '<details class="mt-4" id="cg-demo-accounts">', 1)
    html = html.replace('These public credentials are for local demonstration only.', 'These public, fictional credentials are for the static demonstration only.')
    html = html.replace('Sign In to Workspace', 'Sign In to Workspace')
    html = html.replace('</form>', '<div id="cg-pages-error" class="alert alert-danger mt-3 mb-0" role="alert" hidden></div></form>', 1)
    html = html.replace("Local demonstration only. Use fictional data; no real financial or medical information.", "CareGrid demo · Use sample credentials only.")
    html = html.replace("</body>", '<script src="' + BASE + 'static/js/pages-login.js"></script></body>')
    if 'id="cg-pages-login"' not in html or 'id="loginPassInput"' not in html or "Explore CareGrid" in html:
        raise RuntimeError("Static login form was not exported.")
    html = html.replace("static/js/pages-login.js", "static/js/pages-login.js?v=4")
    # The deployment workflow builds the separate Flutter browser demo.
    mobile_link = ('<aside class="text-center p-3" aria-label="Mobile application demo">'
                   '<a class="btn btn-outline-success" href="mobile/">Open mobile app demo</a>'
                   '<p class="small text-muted mt-2 mb-0">Beneficiary, restaurant and sponsor previews. Use fictional information only.</p>'
                   '</aside>')
    html = html.replace("</body>", mobile_link + "</body>", 1)
    write_page("login.html", html)
    from django.template.loader import render_to_string
    landing = render_to_string("home.html", {
        "login_url": "login.html", "signup_url": "#registration", "demo": True, "pages": True,
    })
    write_page("index.html", landing)

    shutil.copytree(DJANGO / "static", OUT / "static")
    accounts = {email: {"password": password, "role": role} for role, (_, email, password, _) in PAGES.items()}
    login_js = "const demoAccounts = " + json.dumps(accounts) + ";\n"
    login_js += r"""
(() => {
  const form = document.getElementById('cg-pages-login');
  const email = document.getElementById('loginEmailInput');
  const password = document.getElementById('loginPassInput');
  const error = document.getElementById('cg-pages-error');
  if (!form || !email || !password || !error) return;
  try { sessionStorage.removeItem('caregrid.pages.role'); } catch (_) {}
  form.addEventListener('submit', e => {
    e.preventDefault();
    const account = Object.hasOwn(demoAccounts, email.value.trim().toLowerCase()) ?
      demoAccounts[email.value.trim().toLowerCase()] : null;
    if (!account || account.password !== password.value) {
      error.textContent = 'Invalid demo credentials. Choose one of the five web demo accounts below.';
      error.hidden = false;
      return;
    }
    password.value = '';
    try {
      sessionStorage.setItem('caregrid.pages.role', account.role);
    } catch (_) {
      error.textContent = 'Enable browser session storage to continue.';
      error.hidden = false;
      return;
    }
    location.assign(account.role + '.html');
  });
  document.getElementById('cg-pages-submit').disabled = false;
})();
"""
    (OUT / "static/js/pages-login.js").write_text(login_js, encoding="utf-8")
    (OUT / "static/js/pages-signout.js").write_text(
        "document.querySelectorAll('.cg-navbar a.btn-outline-light').forEach(a=>a.addEventListener('click',()=>{try{sessionStorage.removeItem('caregrid.pages.role')}catch(e){}}));",
        encoding="utf-8")
    preview = OUT / "preview-files"
    # Export only the web prototype assets and known static HTML pages, never
    # databases, Python source, .env files, uploaded documents or backend code.
    allowed = {".css", ".js", ".jpg", ".jpeg", ".png", ".svg", ".ico", ".webp", ".woff", ".woff2"}
    for folder in ("admin_portal", "ngo_portal", "labs", "pharmacy_portal", "shared", "chatbot"):
        for src in (WEB / folder).rglob("*"):
            if src.is_file() and src.suffix.lower() in allowed:
                dst = preview / src.relative_to(WEB)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    for pages in PREVIEWS.values():
        for _, name in pages:
            src = WEB / name
            dst = preview / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(paths(src.read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copy2(preview / "labs/templates/dashboard.html", preview / "labs/templates/lab_dashboard.html")

# Use the actual unified sidebar and embedded modules with Pages URLs.
p = OUT / "static/js/workspace.js"
js = p.read_text(encoding="utf-8")
js = js.replace("'/preview-files/", "'" + BASE + "preview-files/")
js = js.replace("'/static/", "'" + BASE + "static/")
js = js.replace("'/login/", "'" + BASE)
js = js.replace(r".replace(/^\/preview-files\//,'')", ".replace(" + repr(BASE + "preview-files/") + ",'')")
p.write_text(js, encoding="utf-8")
# Prevent offline assistant from probing non-existent API endpoints.
for p in OUT.rglob("assistant.js"):
    js = p.read_text(encoding="utf-8")
    js = js.replace("fetch('/api/assistant/", "fetch('" + BASE + "api/assistant/")
    p.write_text(js, encoding="utf-8")
(OUT / ".nojekyll").touch()
print("Exported five CareGrid web workspaces and static assets to", OUT)
