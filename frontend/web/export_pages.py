"""Export the five CareGrid web demo roles to a public static site.

Run from the repository root: python frontend/web/export_pages.py _site /CareGrid/
Uses a fresh temporary SQLite database, never a local project's data.
"""
import os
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

NOTICE = '<div role="note" style="background:#fff4e2;color:#624611;padding:10px 18px;font:600 13px system-ui;border-bottom:1px solid #ebcf9f">Public static FYP demonstration · fictional records only. No secure login, backend, real payment or medical service. <a href="' + BASE + '">Choose a workspace</a>.</div>'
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
        html = re.sub(r'<body\b[^>]*>', lambda m: m[0] + NOTICE, html, count=1)
        html = html.replace("</body>", SCRIPT + "</body>")
        write_page(role + ".html", html)

    # Reuse the original login page styling, but use public role links instead
    # of asking visitors for credentials on a static website.
    html = paths(Client().get(reverse("web_login")).content.decode())
    links = '<div class="d-grid gap-2">' + ''.join(
        '<a class="btn btn-cg-outline text-start p-3" href="' + role + '.html">' + account[0] + ' workspace →</a>'
        for role, account in PAGES.items()) + '</div>'
    html = re.sub(r'<form\b[\s\S]*?</form>\s*<details\b[\s\S]*?</details>\s*<script>[\s\S]*?</script>', lambda _: links, html, count=1)
    html = html.replace("Welcome Back", "Explore CareGrid")
    html = html.replace("Enter your assigned web account credentials", "Select one of the five public demonstration workspaces.")
    html = html.replace("Automatic Role Detection via Credentials", "Five separate demonstration workspaces")
    html = html.replace("Sign in once with your assigned credentials. CareGrid automatically routes you to your authorized workspace", "Explore the five public, fictional CareGrid web workspaces")
    html = re.sub(r'<body\b[^>]*>', lambda m: m[0] + NOTICE, html, count=1)
    if "<form" in html or "loginPassInput" in html:
        raise RuntimeError("Public landing page still contains a credential form.")
    write_page("index.html", html)

    shutil.copytree(DJANGO / "static", OUT / "static")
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
