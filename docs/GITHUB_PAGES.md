# Public CareGrid web demo on GitHub Pages

GitHub Pages serves only static files. This deployment exports the existing five Django web role views using a fresh fictional demo database at build time and copies their existing static workspace modules. No database or backend is deployed.

The public landing page links to all five workspaces; these links are not authentication. Do not submit personal, financial or medical information. Native server-dependent form actions are disabled. Browser-only prototype interactions remain demonstrations. The mobile app is distributed separately.

## Activate
1. Open repository Settings → Pages.
2. Under Build and deployment, select GitHub Actions as Source.
3. Under Actions, select Deploy CareGrid to GitHub Pages → Run workflow (main).
4. Open the URL reported by the successful deployment.

Expected project URL: https://huzaifakamran428.github.io/CareGrid/

The workflow rebuilds when web files change on main. To run the complete Django demo locally, follow DEMO_RUN.md.
