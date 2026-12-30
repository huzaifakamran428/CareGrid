# CareGrid frontend

Extract the full archive into a fresh folder. Open CareGrid-main in VS Code.

## Windows setup

Open PowerShell at the project root. Use Python 3.12 and the existing local launcher.

```powershell
.\Start-Web.cmd
```

Visit http://127.0.0.1:8001/login/ and use the fictional accounts listed in AI_STUDIO.md. Verification codes appear in the terminal. Leave it running. Use a second PowerShell terminal at the same root for Flutter.

```powershell
.\Start-Mobile.cmd
```

For an offline view of the public home page, open AI-DEMO.html. The offline login form does not authenticate. Use the connected local portal for AI Agents.

## NGO Admin walkthrough

The dashboard has one AI Agents entry. Choose Fundraising Agent. On the web the protected URL is /studio/?agent=fundraising. The old public URL /static/fundraising.html now opens the Donor Guide. The pharmacy retains its own Prescription OCR page. The public assistant and support pages are still available.

1. Compare PKR 150,000 in verified needs with PKR 100,000 of authorized funds. Try a different budget to change the shortfall, then restore the original amounts to use the prepared media.
2. Confirm both inputs. Preview the English and Urdu videos. The two silent nine-second videos have embedded text and downloadable subtitles.
3. Choose a language and local time. Load the package, check its details, confirm and queue it. Each language is reviewed separately.
4. Refresh the queue when the scheduled time arrives. Try “How can I donate?”, “عطیہ کیسے دیں؟”, an unknown question, a repeated event ID and “STOP”. Open Evaluation to see session results.
5. On Flutter, sign in as NGO Admin and select AI Agents. The mobile version uses bilingual captions, immediate local publication simulation, viewer replies and session results. MP4 and SRT review and timed scheduling are in the web portal.

## Scope

The new screens are local simulations. No live models, publishing, messaging, billing, or payment processing were added. Gold and Platinum on the landing page are illustrative, independent of the existing licensing rules. The financial figures and agent decisions reset on reload. No backend files, credentials, database tables or API permissions changed. The existing legacy campaign endpoint still accepts its original roles. It is not used by the new workflow. Enforce admin-only approval and publishing on the server when connecting live services.

The original structure and logo are preserved. Digital IDs, receipt numbers, internal keys and identifiers needed for operations are separate from the case labels removed from the interface.
