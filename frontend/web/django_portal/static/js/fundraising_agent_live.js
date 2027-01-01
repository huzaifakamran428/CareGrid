/* Existing CareGrid Agent layout; all business state comes from authorized backend APIs. */
(() => {
  "use strict";
  const stage = document.getElementById("stage");
  const notice = document.getElementById("notice");
  const pulse = document.getElementById("pulse");
  const nav = document.querySelector('nav[aria-label="Campaign stages"]');
  const csrf = document.querySelector("#agent-csrf input[name=csrfmiddlewaretoken]");
  if (!stage || !notice || !pulse || !nav || !csrf) return;
  const API = "/api/mobile/v1/fundraising/";
  const tabs = ["Funding gap", "Video drafts", "Approval", "Queue", "Messages", "Evaluation", "Social connections"];
  const qs = new URLSearchParams(location.search);
  let page = qs.get("tab") === "social" || qs.has("social_connection") || location.hash === "#cg-social-connections" ? 6 : qs.get("tab") === "approval" ? 2 : 0;
  let state = null, loading = null, busy = false, epoch = 0;
  let chosenRun = "", chosenLang = "en", chosenMode = "sandbox", chosenSchedule = "";
  let initialReview = true;
  let evalRun = "", evalMode = null, messageMode = null;
  const requestKeys = new Map();

  function element(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "className") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key === "value") node.value = String(value);
      else if (key === "checked" || key === "disabled" || key === "required") node[key] = Boolean(value);
      else if (key === "onClick") node.addEventListener("click", value);
      else if (key === "onSubmit") node.addEventListener("submit", value);
      else node.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of children.flat(Infinity)) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }
  const h = element;
  const para = t => h("p", {}, t);
  const info = t => h("aside", {}, t);
  const title = t => h("h2", {}, t);
  const small = t => h("small", {}, t);
  const line = (...c) => h("div", {className: "line"}, c);
  const card = (...c) => h("article", {}, c);
  const label = (name, input) => h("label", {}, name, input);
  const field = (type, options = {}) => h("input", {type, ...options});
  const button = (name, handler, options = {}) => h("button", {type: "button", ...options, onClick: handler}, name);
  const submit = name => h("button", {type: "submit", className: "primary"}, name);
  const check = text => {
    const input = field("checkbox", {required: true});
    return {input, label: h("label", {}, input, " ", text)};
  };
  function select(options, value = "") {
    const el = h("select", {required: true});
    for (const [key, name] of options) el.append(h("option", {value: key}, name));
    if ([...el.options].some(o => o.value === String(value))) el.value = String(value);
    return el;
  }
  const rows = xs => Array.isArray(xs) ? xs : [];
  const safeId = value => /^\d+$/.test(String(value)) ? String(value) : (() => { throw new Error("Invalid record identifier."); })();
  const statusText = x => String(x || "not available").replaceAll("_", " ");
  const money = x => x !== null && x !== undefined && x !== "" && Number.isFinite(Number(x))
    ? "PKR " + new Intl.NumberFormat("en-PK", {minimumFractionDigits: 2, maximumFractionDigits: 2}).format(Number(x))
    : "Unavailable";
  const dateText = x => x && Number.isFinite(Date.parse(x)) ? new Date(x).toLocaleString() : "—";
  function localTime() {
    const d = new Date(Date.now() + 10 * 60000);
    return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  function pakistanDate() {
    const parts = new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Karachi", year: "numeric", month: "2-digit", day: "2-digit"}).formatToParts();
    const p = Object.fromEntries(parts.map(x => [x.type, x.value]));
    return p.year + "-" + p.month + "-" + p.day;
  }
  function uuid() {
    if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
    const data = crypto.getRandomValues(new Uint8Array(16));
    data[6] = (data[6] & 15) | 64; data[8] = (data[8] & 63) | 128;
    const x = [...data].map(v => v.toString(16).padStart(2, "0")).join("");
    return x.slice(0, 8) + "-" + x.slice(8, 12) + "-" + x.slice(12, 16) + "-" + x.slice(16, 20) + "-" + x.slice(20);
  }
  function keyFor(scope, body) {
    const k = scope + ":" + JSON.stringify(body);
    if (!requestKeys.has(k)) {
      if (requestKeys.size > 100) requestKeys.delete(requestKeys.keys().next().value);
      requestKeys.set(k, uuid());
    }
    return requestKeys.get(k);
  }
  function message(text) { notice.textContent = text || ""; }
  function errorText(value) {
    if (typeof value?.detail === "string") return value.detail;
    if (Array.isArray(value) && value.every(x => typeof x === "string")) return value.join(" ").slice(0, 500);
    return "Request failed. Check the current data, permissions, or server logs.";
  }
  async function api(path, body) {
    const opts = {credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}};
    if (body !== undefined) {
      opts.method = "POST";
      opts.headers["Content-Type"] = "application/json";
      opts.headers["X-CSRFToken"] = csrf.value;
      opts.body = JSON.stringify(body);
    }
    const response = await fetch(API + path, opts);
    let data;
    try { data = await response.json(); }
    catch { throw new Error("The portal did not return data. Sign in again or check the server."); }
    if (!response.ok) {
      const err = new Error(errorText(data));
      err.status = response.status;
      throw err;
    }
    return data;
  }
  function updatePulse() {
    if (!state) {
      pulse.textContent = "Waiting for authorized workspace data.";
      return;
    }
    const s = state.supervisor;
    const target = state.accounts.configuration.automation_mode || "sandbox";
    const ready = rows(state.accounts.ready_runs).filter(r => !rows(r.reviewed_modes).includes(target)).length;
    const queued = rows(state.accounts.publications).filter(p => p.status === "queued").length;
    pulse.textContent = (s.enabled ? "Autonomous monitoring enabled" : "Autonomous monitoring paused") +
      " · " + (ready ? ready + " ready video candidate" + (ready === 1 ? "" : "s") : "No ready candidates") +
      " · " + queued + " queued" + (s.last_outcome ? " · " + statusText(s.last_outcome) : "") +
      (state.accounts.configuration.publishing ? " · Live publishing enabled" : " · Sandbox only");
  }
  function latestNeed(workspace, month) {
    return rows(workspace.needs).filter(n => n.month === month).sort((a, b) =>
      (Date.parse(b.verified_at || "1970-01-01") - Date.parse(a.verified_at || "1970-01-01")) || Number(b.id) - Number(a.id))[0];
  }
  async function refreshState() {
    if (loading) return loading;
    loading = (async () => {
      const [intelligence, workspace, supervisor, runs, accounts] = await Promise.all([
        api("intelligence/"), api("workspace/"), api("supervisor/"), api("agent/runs/"), api("social/accounts/")
      ]);
      const need = latestNeed(workspace, intelligence.month);
      const gapRecord = need && rows(workspace.gaps).find(g => String(g.need_id) === String(need.id));
      let gap = null;
      if (gapRecord) {
        try { gap = await api("gaps/" + safeId(gapRecord.id) + "/"); } catch { /* scan may be stale; never invent current gap */ }
      }
      state = {intelligence, workspace, supervisor, runs: rows(runs.runs), accounts, need, gap};
      updatePulse();
      return state;
    })();
    try { return await loading; } finally { loading = null; }
  }
  async function refreshAfterWrite() {
    if (loading) { try { await loading; } catch {} }
    return refreshState();
  }
  function action(fn) {
    return async e => {
      e?.preventDefault();
      if (busy) return;
      busy = true;
      const active = e?.submitter || e?.currentTarget;
      const canDisable = active instanceof HTMLButtonElement;
      if (canDisable) active.disabled = true;
      message("Working…");
      try { await fn(); }
      catch (err) { message(err instanceof Error ? err.message : "Request failed."); }
      finally { if (canDisable && active.isConnected) active.disabled = false; busy = false; }
    };
  }
  function updateNav() {
    nav.replaceChildren(...tabs.map((name, i) =>
      button((i + 1) + "  " + name, () => show(i), {"aria-current": i === page ? "step" : null})));
  }
  function show(i) {
    if (busy) return;
    page = i;
    if (i === 2) initialReview = true;
    message("");
    render();
  }
  function go(i) {
    page = i;
    render();
  }
  const refreshButton = () => button("Refresh data", action(async () => {
    await refreshState(); if (page === 2) initialReview = true; render(); message("Workspace refreshed.");
  }));
  function render() {
    epoch += 1;
    updateNav();
    if (!state) {
      stage.replaceChildren(card(title("Waiting for workspace"), para("Load the authorized backend data."), refreshButton()));
      return;
    }
    [funding, drafts, approval, queue, messages, evaluation, connections][page]();
  }

  function funding() {
    const i = state.intelligence, s = state.supervisor, month = i.month;
    const n = state.need, b = i.budget, snap = i.latest, gap = state.gap;
    const budget = field("number", {min: "0", max: "9999999999.99", step: "0.01", required: true, value: b?.amount ?? ""});
    const need = field("number", {min: "0", max: "9999999999.99", step: "0.01", required: true, value: n?.amount ?? ""});
    const evidence = field("text", {required: true, minlength: "6", maxlength: "200", placeholder: "Verified finance record reference"});
    const bCheck = check("I confirm this budget is authorized by the NGO.");
    const nCheck = check("I have verified this financial need and its evidence.");
    const monthLabel = new Date(month + "T12:00:00").toLocaleDateString("en-US", {month: "long", year: "numeric"});

    const budgetButton = button("Save authorized budget", action(async () => {
      if (!budget.reportValidity() || !bCheck.input.reportValidity()) { message("Confirm the authorized budget first."); return; }
      await api("budgets/", {month, amount: budget.value, confirmed: true});
      await refreshAfterWrite(); render(); message("Authorized budget saved. The opted-in supervisor will rescan.");
    }));
    const needButton = button("Save verified need", action(async () => {
      if (!need.reportValidity() || !evidence.reportValidity() || !nCheck.input.reportValidity()) {
        message("Enter verified need, evidence reference and confirmation."); return;
      }
      const data = {month, amount: need.value, evidence_reference: evidence.value.trim(), confirmed: true};
      const row = await api("needs/", {...data, request_key: keyFor("need", data)});
      let detail = null;
      try {
        if (state.intelligence.budget) detail = await api("needs/" + safeId(row.id) + "/gap/", {});
      } catch (err) {
        await refreshAfterWrite(); render();
        message("Verified need saved. Gap analysis is pending: " + err.message);
        return;
      }
      await refreshAfterWrite(); render();
      message(detail ? "Verified need saved. Recorded shortfall: " + money(detail.shortfall) + "."
        : "Verified need saved. Authorize a budget to calculate the gap.");
    }));
    const form = h("form", {onSubmit: e => e.preventDefault()},
      label("Authorized budget (PKR)", budget), bCheck.label, budgetButton,
      h("hr"), label("Verified need (PKR)", need), label("Evidence reference", evidence),
      nCheck.label, needButton);
    const left = card(title(monthLabel + " · Verified funding"), para("Use the NGO's verified financial records. The agent detects current gaps when monitoring is enabled."),
      n ? info("Latest requirement: " + money(n.amount) + " · " + statusText(n.source_kind)) : info("No verified requirement has been recorded for this month."),
      h("details", {open: !b}, h("summary", {}, "Initial budget authorization and optional verified need"),
        para("The agent continuously reconciles current lab and medicine demand. Enter a manual aggregate only if it is independently verified; do not double count the ledger."),
        form), receiptForm());

    const current = gap?.current === true;
    const display = current ? money(gap.shortfall) : "Pending";
    const pct = current && Number(gap.verified_requirement) > 0
      ? Math.max(0, Math.min(100, 100 * Number(gap.authorized_budget) / Number(gap.verified_requirement))) : null;
    const right = card(small("MONTHLY SHORTFALL"), h("h2", {className: "metric"}, display),
      pct !== null ? h("progress", {max: "100", value: pct, "aria-label": "Verified requirement covered"}) : null,
      para(current ? (pct === null ? "Current verified requirement and budget available." : "The authorized budget covers " + pct.toFixed(1) + "% of verified need.")
        : "No current verified gap is available. Await financial reconciliation or save verified inputs."),
      snap ? info("Last financial scan: " + dateText(snap.created_at) + " · " +
        (snap.blocked ? "reconciliation blocked" : statusText(snap.financial_status || "observed") + " · shortfall " + money(snap.shortfall))) : info("No financial scan has been recorded."),
      snap ? h("ol", {}, h("li", {}, "Committed obligations: " + money(snap.committed)),
        h("li", {}, "Eligible unfunded needs: " + money(snap.eligible_unfunded)),
        h("li", {}, "Effective need: " + money(snap.effective_need)),
        h("li", {}, "Authorized monthly budget: " + money(snap.authorized_budget)),
        h("li", {}, "Uncommitted authorized budget: " + money(snap.available_budget)),
        h("li", {}, "Reconciled shortfall: " + money(snap.shortfall))) : null,
      title("Autonomous monitoring"),
      info((s.enabled ? "Enabled" : "Paused / not yet enabled") + " · " + statusText(s.last_outcome)),
      para("Last scan: " + dateText(s.last_scan_at) + " · Next scan: " + dateText(s.next_scan_at)));
    const interval = field("number", {min: "60", max: "86400", step: "1", value: s.scan_interval || 300, required: true});
    right.append(label("Scan interval (seconds)", interval),
      line(button(s.enabled ? "Update interval" : "Enable monitoring", action(async () => {
        if (!interval.reportValidity()) return;
        if (!s.enabled && !window.confirm("Enable autonomous monitoring for this NGO? Campaign drafts may be generated automatically. Publishing still requires human approval.")) { message("No changes made."); return; }
        await api("supervisor/", {enabled: true, scan_interval: Number(interval.value)});
        await refreshAfterWrite(); render(); message("Autonomous monitoring enabled for this NGO.");
      }), {className: "primary"}), s.enabled ? button("Pause monitoring", action(async () => {
        if (!window.confirm("Pause this NGO's autonomous agent and future automatic work? In-flight operations may finish.")) { message("No changes made."); return; }
        await api("supervisor/", {enabled: false, scan_interval: Number(s.scan_interval || 300)});
        await refreshAfterWrite(); render(); message("Autonomous monitoring paused.");
      })) : null, refreshButton()),
      h("details", {}, h("summary", {}, "Recent agent activity"),
        rows(s.tasks).length ? h("ol", {}, rows(s.tasks).slice(0, 8).map(t => h("li", {}, "Task " + t.id + " · " + statusText(t.state) + " · " + statusText(t.outcome) + " · " + dateText(t.updated_at)))) : para("No tasks yet."),
        rows(s.events).slice(0, 8).map(v => para(statusText(v.code) + " · " + dateText(v.created_at)))),
      h("details", {}, h("summary", {}, "Advisory forecast"),
        para("Next month: " + (i.forecast?.month || "—") + " · " + statusText(i.forecast?.confidence)),
        para("Estimated need: " + money(i.forecast?.estimated_need)), para("Estimated gap: " + money(i.forecast?.estimated_gap)), para("Forecasts do not authorize spending or publication.")),
      line(button("Review ready video", () => show(2), {className: "primary"}), button("View video drafts", () => show(1))));
    stage.replaceChildren(left, right);
  }

  function receiptForm() {
    const i = state.intelligence, b = i.budget;
    const section = h("details", {}, h("summary", {}, "Reconcile settled financial receipt"));
    if (!b) { section.append(para("An authorized current-month budget is required.")); return section; }
    const reference = field("text", {required: true, minlength: 6, maxlength: 100, pattern: "[A-Za-z0-9._:\\-]{6,100}", placeholder: "Opaque finance record reference"});
    const amount = field("number", {required: true, min: "0.01", step: "0.01"});
    const day = field("date", {required: true, max: pakistanDate(), value: pakistanDate()});
    const disposition = select([["already_budgeted", "Already included in authorized budget"], ["added_to_budget", "Add settled amount to budget"]]);
    const settled = check("I confirm this amount was received and settled.");
    const allocated = check("I confirm the chosen allocation and budget change.");
    section.append(para("Current authorized budget: " + money(b.amount) + ". This records settlement evidence; it does not send money."),
      h("form", {onSubmit: action(async () => {
        await api("intelligence/receipts/", {reference: reference.value.trim(), amount: amount.value,
          received_at: day.value, month: i.month, disposition: disposition.value, expected_budget: b.amount,
          expected_budget_version: b.version, confirmed_settled: settled.input.checked, confirmed_allocation: allocated.input.checked});
        await refreshAfterWrite(); render(); message("Receipt reconciliation recorded.");
      })}, label("Finance receipt reference", reference), label("Settled amount (PKR)", amount), label("Received date", day),
        label("Allocation", disposition), settled.label, allocated.label, submit("Reconcile receipt")),
      rows(i.receipts).slice(0, 6).map(r => info(money(r.amount) + " · " + statusText(r.disposition) + " · " + r.received_at)));
    return section;
  }

  function runSelect(onlyReady, selected) {
    const values = onlyReady ? rows(state.accounts.ready_runs) : state.runs;
    const opts = [["", values.length ? "Select a campaign run" : "No campaign runs available"],
      ...values.map(r => [r.id, "Run " + r.id + (r.amount !== undefined ? " · " + money(r.amount) : " · " + statusText(r.stage))])];
    return select(opts, selected);
  }
  function readyRun(id) {
    return rows(state.accounts.ready_runs).find(r => String(r.id) === String(id));
  }
  function media(run, lang) {
    const path = API + "agent/runs/" + safeId(run) + "/" + (lang === "ur" ? "ur" : "en");
    const video = h("video", {controls: true, playsinline: true, preload: "metadata", src: path + ".mp4",
      "aria-label": (lang === "ur" ? "Urdu" : "English") + " generated candidate"});
    video.addEventListener("error", () => message("Video is unavailable or no longer current. Refresh the candidate and check the worker logs."));
    return h("div", {}, video, line(h("a", {href: path + ".mp4", download: ""}, "Download MP4"),
      h("a", {href: path + ".srt", download: ""}, "Subtitles · SRT")));
  }
  function drafts() {
    if (!chosenRun || !state.runs.some(r => String(r.id) === String(chosenRun))) {
      chosenRun = String(rows(state.accounts.ready_runs)[0]?.id || state.runs[0]?.id || "");
    }
    const run = runSelect(false, chosenRun);
    const selected = state.runs.find(r => String(r.id) === String(chosenRun));
    run.addEventListener("change", () => { chosenRun = run.value; render(); });
    const summary = card(title("Creative plan and generation"),
      para(selected ? "Loading run " + selected.id + "…" : "No verified agent runs available."));
    stage.replaceChildren(card(title("AI-generated video drafts"), label("Campaign run", run),
      selected ? info("Stage: " + statusText(selected.stage) + (selected.last_error ? " · " + selected.last_error : "")) : info("Enable autonomous monitoring and provide verified inputs to generate a campaign."),
      line(refreshButton(), button("Funding gap", () => show(0)))), summary);
    if (!selected) return;
    const thisEpoch = epoch;
    api("agent/runs/" + safeId(selected.id) + "/creative/").then(data => {
      if (thisEpoch !== epoch) return;
      const plan = data.creative_plan;
      summary.replaceChildren(...[title("Creative plan and generation"),
        plan ? info(statusText(plan.provider) + " · " + plan.model + " · " + statusText(plan.focus)) : para("The agent has not created a plan yet."),
        plan ? para("Priority: " + statusText(plan.urgency) + " · Format: " + plan.aspect_ratio + " · " + plan.resolution) : null,
        data.video_job ? info("Provider job: " + statusText(data.video_job.status) +
          (data.video_job.error_code ? " · " + data.video_job.error_code : "")) : plan?.provider === "local" ? para("Local draft rendering; no billable provider request.") : null,
        plan?.prompt ? h("details", {}, h("summary", {}, "View generated video prompt"), para(plan.prompt)) : null,
        data.plan_digest ? h("details", {}, h("summary", {}, "Verified plan digest"), h("code", {}, data.plan_digest)) : null,
        data.current === false ? info("This source is no longer current. Obtain a new verified candidate before approving.") : null].filter(x => x != null));
      const ready = readyRun(selected.id);
      if (!ready || data.current !== true) return;
      for (const lang of ["en", "ur"].filter(l => rows(ready.languages).includes(l))) {
        const t = plan?.languages?.[lang];
        stage.append(card(title((lang === "ur" ? "Urdu" : "English") + " · Run " + selected.id),
          para("Verified private candidate · " + money(ready.amount)),
          media(selected.id, lang),
          t ? h("aside", {dir: "auto", lang}, t.headline, h("br"), rows(t.narration).join(" ")) : null,
          button("Review package", () => { chosenRun = String(selected.id); chosenLang = lang; show(2); }, {className: "primary"})));
      }
    }).catch(err => { if (thisEpoch === epoch) summary.replaceChildren(title("Creative plan and generation"), info(err.message), refreshButton()); });
  }

  function approval() {
    const autoMode = state.accounts.configuration.automation_mode || "sandbox";
    const pending = rows(state.accounts.ready_runs).filter(r => !rows(r.reviewed_modes).includes(autoMode));
    const shouldAuto = initialReview;
    initialReview = false;
    if (shouldAuto || !readyRun(chosenRun)) {
      chosenRun = String(pending.find(r => String(r.id) === chosenRun)?.id || pending[0]?.id || "");
      chosenMode = autoMode; chosenSchedule = "";
    }
    const run = runSelect(true, chosenRun);
    const lang = select([["en", "English"], ["ur", "Urdu"]], chosenLang);
    const account = state.accounts.account;
    const c = state.accounts.configuration;
    const liveAllowed = c.publishing && !!account && ["connected", "legacy"].includes(account.status);
    const mode = select([["sandbox", "Sandbox"], ["live", "Live Facebook Page"]], chosenMode);
    mode.querySelector('[value="live"]').disabled = !liveAllowed;
    const when = field("datetime-local", {required: true, value: chosenSchedule || localTime()});
    const panel = card(title("Exact review package"), para("Load a package to check the publication's video, caption, destination, and schedule."));
    let loaded = null;
    const reviewEpoch = epoch;
    let revision = 0;
    function invalidated() {
      revision += 1;
      chosenRun = run.value; chosenLang = lang.value; chosenMode = mode.value; chosenSchedule = when.value;
      loaded = null;
      panel.replaceChildren(title("Exact review package"), para("Selection changed. Reload the package before making a decision."));
      const ready = readyRun(run.value);
      for (const option of lang.options) option.disabled = !ready || !rows(ready.languages).includes(option.value);
      if (lang.selectedOptions[0]?.disabled && ready?.languages?.length) lang.value = ready.languages[0];
    }
    for (const el of [run, lang, mode, when]) el.addEventListener("change", invalidated);
    async function loadPackage(automatic) {
      if (!run.value) throw new Error("No current unreviewed video; wait for the autonomous worker.");
      const requestRevision = ++revision;
      const selectedRun = safeId(run.value);
      let query = "";
      if (!automatic) {
        const instant = new Date(when.value);
        if (!Number.isFinite(instant.getTime())) throw new Error("Choose a valid publication time.");
        query = "?" + new URLSearchParams({language: lang.value, mode: mode.value, scheduled_for: instant.toISOString()});
      }
      const result = await api("social/runs/" + selectedRun + "/review/" + query);
      if (epoch !== reviewEpoch || revision !== requestRevision || String(run.value) !== selectedRun) return;
      const selected = {run: selectedRun, language: result.language, mode: result.mode, scheduled_for: result.scheduled_for};
      if (automatic) {
        lang.value = result.language; mode.value = result.mode;
        const d = new Date(result.scheduled_for);
        when.value = new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0,16);
      }
      loaded = Object.freeze({...selected, expected_digest: result.package_digest});
      const decisionCheck = check("I reviewed this exact video, language, caption, destination, Page, and schedule.");
      const reason = h("textarea", {maxlength: "500", rows: "2", placeholder: "Optional approval note; required for rejection"});
      const approve = button("Approve and queue", action(() => decide("approved")), {className: "primary", disabled: true});
      const reject = button("Reject", action(() => decide("rejected")), {disabled: true});
      decisionCheck.input.addEventListener("change", () => { approve.disabled = reject.disabled = !decisionCheck.input.checked; });
      async function decide(decision) {
        if (!loaded || !decisionCheck.input.checked) throw new Error("Load and confirm the current review package.");
        if (decision === "rejected" && !reason.value.trim()) throw new Error("A rejection reason is required.");
        const {run: runId, ...payload} = loaded;
        await api("social/runs/" + runId + "/review/", {...payload, decision, confirmed: true, reason: reason.value.trim()});
        loaded = null;
        await refreshAfterWrite(); go(3);
        message(decision === "approved" ? "Approved and queued. The enabled social worker will process the schedule." : "Rejection recorded.");
      }
      panel.replaceChildren(title("Review exact video · Run " + selected.run), media(selected.run, selected.language),
        h("aside", {lang: selected.language, dir: "auto"}, result.caption),
        para("Mode: " + result.mode + " · Page: " + result.page_id),
        para("Scheduled: " + dateText(result.scheduled_for)), para("Donation destination: " + (result.destination || "Not configured")),
        small("MP4 · SHA-256"), h("code", {}, result.file_sha256),
        h("details", {}, h("summary", {}, "Review and manifest digests"), h("code", {}, result.package_digest), h("br"), h("code", {}, result.manifest_digest)),
        decisionCheck.label, label("Reviewer note", reason), line(approve, reject,
          button("Refresh recommended review", action(() => loadPackage(true)))));
      message("Review the actual video and its details; approve once to queue automatic publication.");
    }
    const form = h("form", {onSubmit: action(() => loadPackage(false))}, label("Campaign run", run), label("Language", lang), label("Mode", mode),
      label("Schedule in local time", when), submit("Reload exact video package"));
    stage.replaceChildren(card(title("Publication approval"),
      para("Every video requires an explicit human decision before the worker may publish it."),
      info("Configured automatic mode: " + autoMode + ". " +
        (!liveAllowed ? "Live publishing requires a verified Page and server configuration." : "Connected Page: " + account.name + " · " + account.page_id)),
      h("details", {}, h("summary", {}, "Review settings / reload"), form),
      line(button("Social connections", () => show(6)), refreshButton())), panel);
    const ready = readyRun(run.value);
    for (const option of lang.options) option.disabled = !ready || !rows(ready.languages).includes(option.value);
    if (lang.selectedOptions[0]?.disabled && ready?.languages?.length) lang.value = ready.languages[0];
    if (shouldAuto && run.value) {
      loadPackage(true).catch(err => {
        if (epoch !== reviewEpoch || revision !== 1) return;
        panel.replaceChildren(title("Review unavailable"), info(err.message),
          button("Retry recommended review", action(() => loadPackage(true))));
      });
    } else if (!run.value) {
      panel.replaceChildren(title("Waiting for a current video"), para(state.accounts.review_blocker || "The agent prepares candidates automatically. Once a new one is ready, open Approval."));
    }
  }

  function publicationRow(p) {
    const box = h("aside", {}, h("b", {}, "Publication " + p.id + " · Run " + p.run_id + " · " + p.language.toUpperCase()), h("br"),
      "Mode: " + p.mode + " · " + statusText(p.status), h("br"), "Scheduled: " + dateText(p.scheduled_for),
      p.receipt_id ? h("p", {}, "Receipt: " + p.receipt_id) : null,
      p.last_error ? h("p", {}, "Worker outcome: " + statusText(p.last_error)) : null);
    if (p.status === "queued") box.append(button("Cancel queued publication", action(async () => {
      if (!window.confirm("Cancel this queued publication?")) { message("No changes made."); return; }
      await api("social/publications/" + safeId(p.id) + "/cancel/", {});
      await refreshAfterWrite(); render(); message("Publication cancelled.");
    })));
    if (p.status === "uncertain") box.append(para("Remote outcome is uncertain. Reconcile manually on the Page; do not replay this operation."));
    return box;
  }
  function queue() {
    const list = rows(state.accounts.publications);
    const count = x => list.filter(p => p.status === x).length;
    stage.replaceChildren(card(title("Publication queue"), para("Latest " + list.length + " stored publication records."),
      list.length ? list.map(publicationRow) : info("No packages approved yet."),
      line(refreshButton(), button("Review a video", () => show(2)))),
      card(title("Viewer engagement"), h("div", {className: "metric"}, count("published") + " live · " + count("simulated") + " sandbox"),
        h("ol", {}, h("li", {}, count("queued") + " queued"), h("li", {}, count("submitted") + " submitted / awaiting provider confirmation"),
          h("li", {}, count("blocked") + " blocked · " + count("uncertain") + " uncertain")),
        !state.supervisor.enabled ? info("The NGO supervisor is paused. Enable monitoring to process automatic work.") : para("The social worker processes due approved publications and confirms provider receipts."),
        button("Open inbox", () => show(4))));
  }

  function defaultObservationMode() {
    return state.accounts.configuration.automation_mode === "live" || rows(state.accounts.publications).some(p => p.mode === "live") ? "live" : "sandbox";
  }
  function inboxRows(container) {
    const publications = rows(state.accounts.publications);
    const ex = rows(state.accounts.exchanges).filter(e => (e.mode || publications.find(p => p.id === e.publication_id)?.mode) === messageMode);
    container.replaceChildren(title(messageMode === "live" ? "Live donor inbox" : "Sandbox interactions"),
      para("Recent persisted interactions. Unknown questions are escalated to staff in the original Page inbox; raw messages are not retained."),
      ex.length ? ex.map(e => info("Event " + e.id + " · Publication " + e.publication_id + " · " + statusText(e.channel) +
        " · " + statusText(e.intent) + " · " + statusText(e.status) + (e.reply ? " — " + e.reply : ""))) :
        info(messageMode === "live" ? "No live viewer events recorded yet. Write a new comment or message from an authorized viewer account." : "No sandbox viewer events yet."),
      line(refreshButton(), button("Evaluate results", () => { evalMode = messageMode; evalRun = ""; show(5); })));
  }
  function messages() {
    if (!messageMode) messageMode = defaultObservationMode();
    const c = state.accounts.configuration, account = state.accounts.account;
    const selector = select([["live", "Live Facebook Page"],["sandbox", "Sandbox"]], messageMode);
    selector.addEventListener("change", () => { messageMode = selector.value; render(); });
    const inbox = card();
    inboxRows(inbox);
    const left = card(title("Viewer messages"), label("Mode", selector));
    if (messageMode === "live") {
      const pubs = rows(state.accounts.publications).filter(p => p.mode === "live");
      const confirmed = pubs.filter(p => p.status === "published");
      const scopes = rows(account?.permissions);
      const connected = account?.status === "connected" || account?.status === "legacy";
      const legacy = account?.status === "legacy";
      const comments = c.engagement && connected && (legacy || (scopes.includes("pages_read_engagement") && scopes.includes("pages_manage_engagement")));
      const messenger = c.engagement && connected && (legacy || (scopes.includes("pages_messaging") && scopes.includes("pages_manage_metadata") && scopes.includes("pages_read_engagement")));
      left.append(para("Connected Page: " + (account?.name || "Not connected")),
        info(confirmed.length + " confirmed live publication(s) · " + pubs.filter(p => p.status === "submitted").length + " awaiting provider confirmation"),
        info(!state.supervisor.enabled ? "Supervisor paused; enable monitoring to receive viewer events." : !connected ? "Connect a valid Page first." : !c.engagement ? "Enable live engagement in the launcher (--engagement)." : comments ? "Live comments: polling enabled. Replies only to authorized, supported viewer questions." : "Live comments: reconnect with pages_read_engagement and pages_manage_engagement (and pages_read_user_content if required)."),
        info(!messenger ? "Messenger: enable engagement and grant Page messaging, metadata and read engagement." : c.messenger_poll ? "Messenger: bounded local inbox polling enabled." : account.messenger_subscribed ? "Messenger: Page subscription enabled; signed HTTPS webhook delivery must be registered in Meta." : "Messenger: enable local polling (--messenger-poll) or configure signed HTTPS webhooks."),
        !confirmed.length ? info("Wait for a provider-confirmed publication in Queue before donor assistance begins.") : null,
        para("Test with a new viewer question, for example ‘How can I donate?’ or ‘How much do you need?’. The Page's own messages and unsupported questions are not automatic replies."),
        line(refreshButton(), button("Social connections", () => show(6)), button("Check queue", () => show(3))));
      stage.replaceChildren(left, inbox);
      return;
    }
    const pubs = rows(state.accounts.publications).filter(p => p.mode === "sandbox" && p.status === "simulated");
    left.append(para("Synthetic events never contact a real viewer."));
    if (!pubs.length) {
      left.append(info("No confirmed sandbox publication. Approve and process a sandbox video before sending test messages."),
        button("Check queue", () => show(3)));
    } else {
      const pub = select(pubs.map(p => [p.id, "Publication " + p.id + " · " + p.language.toUpperCase()]));
      const channel = select([["comment", "Comment"], ["messenger", "Messenger"]]);
      const event = field("text", {required: true, maxlength: 100, value: "test-" + uuid()});
      const viewer = field("text", {required: true, maxlength: 100, value: "viewer-" + uuid().slice(0, 8)});
      const question = h("textarea", {required: true, maxlength: "500", dir: "auto", placeholder: "Enter a fictional question"});
      const answer = info("Waiting for a sandbox question.");
      answer.setAttribute("role", "status");
      left.append(title("Simulate viewer message"), para("Synthetic details only. Never enter personal, bank, card or OTP information."),
        h("form", {onSubmit: action(async () => {
          const result = await api("social/publications/" + safeId(pub.value) + "/simulate/", {
            channel: channel.value, event_id: event.value.trim(), viewer_id: viewer.value.trim(), message: question.value.trim()
          });
          answer.textContent = result ? "Event " + result.id + " · " + statusText(result.status) + (result.reply ? " — " + result.reply : "") : "Event ignored.";
          event.value = "test-" + uuid();
          await refreshAfterWrite(); inboxRows(inbox); message("Sandbox event recorded. The social worker handles queued replies.");
        })}, label("Publication", pub), label("Channel", channel),
          h("div", {className: "grid"}, label("Event ID", event), label("Viewer ID", viewer)),
          label("Question", question), line(button("How can I donate?", () => { question.value = "How can I donate?"; }),
            button("عطیہ کیسے دیں؟", () => { question.value = "عطیہ کیسے دیں؟"; }, {lang: "ur"})),
          h("br"), submit("Send sandbox message")), answer);
    }
    stage.replaceChildren(left, inbox);
  }

  function evaluation() {
    if (!evalMode) evalMode = defaultObservationMode();
    const publishedRuns = rows(state.accounts.publications).filter(p => p.mode === evalMode);
    const preferred = publishedRuns.find(p => p.status === (evalMode === "live" ? "published" : "simulated")) || publishedRuns[0];
    if (!state.runs.some(r => String(r.id) === evalRun)) evalRun = String(preferred?.run_id || state.runs[0]?.id || "");
    const run = runSelect(false, evalRun);
    const mode = select([["live", "Live Facebook Page"], ["sandbox", "Sandbox"]], evalMode);
    run.addEventListener("change", () => { evalRun = run.value; render(); });
    mode.addEventListener("change", () => { evalMode = mode.value; evalRun = ""; render(); });
    const result = card(title("Campaign evaluation"), para(evalRun ? "Loading recorded observations…" : "No campaign runs to evaluate."));
    stage.replaceChildren(card(title("Evaluation"), para("Inspect measured campaign outcomes separately for sandbox and live publications."),
      label("Campaign run", run), label("Mode", mode),
      evalMode === "live" && !state.accounts.configuration.insights ? info("Live insights are disabled. Start the launcher with --insights and grant read_insights.") : null,
      evalMode === "live" && state.accounts.account?.status === "connected" && !rows(state.accounts.account?.permissions).includes("read_insights") ? info("The connected token lacks read_insights; reconnect with the permission.") : null,
      line(refreshButton(), button(evalMode === "live" ? "Refresh live evaluation" : "Record evaluation snapshot", action(async () => {
          if (!run.value) return;
          const selected = {mode: mode.value, request_key: uuid()};
          await api("social/runs/" + safeId(run.value) + "/evaluation/", selected);
          await refreshAfterWrite(); render(); message("Evaluation snapshot recorded.");
        }), {disabled: !evalRun, className: "primary"})), donationEvidence()), result);
    if (!evalRun) return;
    const thisEpoch = epoch;
    api("social/runs/" + safeId(evalRun) + "/evaluation/?mode=" + encodeURIComponent(evalMode)).then(data => {
      if (thisEpoch !== epoch) return;
      const c = data.current || {}, snapshots = rows(data.snapshots);
      const measured = snapshots.find(s => s.observations?.total_lifetime_video_plays != null);
      const counts = x => Object.entries(x || {}).map(([k,v]) => statusText(k) + ": " + v).join(" · ") || "None recorded";
      result.replaceChildren(...[
        title("Campaign evaluation · " + statusText(evalMode)),
        evalMode === "live" ? info((c.confirmed_live_publications ?? 0) + " provider-confirmed video(s)") : null,
        small("ATTESTED SETTLED RECEIPTS"),
        h("h2", {className:"metric"}, evalMode === "live" ? money(c.officer_attested_pkr) : "Sandbox only"),
        para("Original verified gap: " + money(c.original_verified_gap_pkr)),
        para("Recorded viewer events: " + (c.inbound_events ?? "Unavailable") + " · Replies: " + (c.reply_count ?? "Unavailable")),
        para("Publication status: " + counts(c.publication_status_counts)),
        para("Observed intents: " + counts(c.observed_intents)),
        para("Recorded channels: " + counts(c.observed_channels)),
        evalMode === "live" ? para("Last measured lifetime video plays: " +
          (measured ? measured.observations.total_lifetime_video_plays + " · " + dateText(measured.created_at) : "Unavailable (not zero)")) : null,
        evalMode === "live" && snapshots.length ? rows(snapshots[0].observations?.facebook_video_insights).map(v =>
          info("Video publication " + v.publication_id + " · " + statusText(v.state) + (v.lifetime_views != null ? " · " + v.lifetime_views + " plays" : ""))) : null,
        evalMode === "live" ? para("Recent confirmed live campaigns are sampled automatically after publication and every 15 minutes. Insights can be delayed by Facebook.") : null,
        para(c.attribution_note || "Receipt evidence is not proof of total campaign donations."),
        c.attested_receipts_percent_of_original_gap != null ? info("Attested receipts equal " + c.attested_receipts_percent_of_original_gap + "% of the original gap.") : null,
        title("Agent recommendations"),
        rows(c.recommendations).length ? h("ol", {}, rows(c.recommendations).map(r => h("li", {}, typeof r === "string" ? r : JSON.stringify(r)))) : para("No recommendations yet."),
        c.next_cycle ? h("details", {}, h("summary", {}, "Next cycle guidance"), para("Status: " + statusText(c.next_cycle.status) + ". A fresh verified gap and human review are required.")) : null,
        title("Recent evaluation snapshots"),
        snapshots.length ? snapshots.map(s => info(dateText(s.created_at) + " · " + (s.observations?.reply_count ?? 0) + " recorded replies")) : para("No snapshots yet.")
      ].flat().filter(x => x != null));
    }).catch(err => { if (thisEpoch === epoch) result.replaceChildren(title("Campaign evaluation"), info(err.message), refreshButton()); });
  }

  function donationEvidence() {
    const section = h("details", {}, h("summary", {}, "Record live donation evidence"));
    const pubs = rows(state.accounts.publications).filter(p => p.mode === "live" && p.live_publication_confirmed);
    if (!pubs.length) { section.append(para("A confirmed live publication is required.")); return section; }
    const pub = select(pubs.map(p => [p.id, "Publication " + p.id + " · Run " + p.run_id]));
    const ref = field("text", {required:true, minlength:6, maxlength:100, placeholder:"Opaque finance record reference"});
    const amount = field("number", {required:true, min:"0.01", max:"9999999999.99", step:"0.01"});
    const day = field("date", {required:true, max:pakistanDate(), value:pakistanDate()});
    const confirmed = check("I attest that this receipt was received and settled.");
    section.append(para("Record finance evidence only. This does not collect money or change the authorized budget."),
      h("form", {onSubmit:action(async () => {
        await api("social/publications/" + safeId(pub.value) + "/donation-evidence/", {
          reference:ref.value.trim(), amount:amount.value, received_at:day.value, confirmed_settled:confirmed.input.checked
        });
        await refreshAfterWrite(); render(); message("Settled donation evidence recorded.");
      })}, label("Publication", pub), label("Finance reference",ref), label("Amount (PKR)",amount), label("Received date",day),
        confirmed.label, submit("Record receipt evidence")));
    return section;
  }

  function connections() {
    const c = state.accounts.configuration, account = state.accounts.account;
    const left = card(title("Social media connections"), para("Connect a verified Facebook Page for this NGO. The worker can publish approved videos and handle authorized viewer interactions."),
      account ? info(account.name + " · " + statusText(account.status)) : info("No Facebook Page connected."),
      button("Connect with Facebook", action(async () => {
        const result = await api("social/accounts/oauth/start/", {});
        const url = new URL(result.authorization_url);
        if (url.protocol !== "https:" || url.hostname !== "www.facebook.com" || url.username || url.password || url.port ||
            !/^\/v\d+\.\d+\/dialog\/oauth$/.test(url.pathname)) throw new Error("Unexpected authorization address.");
        location.assign(url.href);
      }), {className:"primary", disabled:!c.oauth}),
      !c.oauth ? para("Facebook OAuth requires the configured HTTPS CareGrid portal and Meta application.") : null);
    const flow = rows(state.accounts.flows).find(f => f.status === "choose" && rows(f.pages).length);
    if (flow) {
      const candidate = select(flow.pages.map(p => [p.page_id,p.name + " · " + p.page_id]));
      left.append(h("form", {onSubmit:action(async () => {
        if (!window.confirm("Connect the selected Facebook Page to this NGO?")) { message("No changes made."); return; }
        await api(c.manual ? "social/accounts/manual/confirm/" : "social/accounts/oauth/confirm/", {flow_id:flow.id,page_id:candidate.value});
        await refreshAfterWrite(); render(); message("Facebook Page connected.");
      })}, label("Select authorized Facebook Page",candidate), submit("Confirm Page connection")));
    } else if (qs.get("social_connection") === "failed") left.append(info("Facebook did not confirm the authorization. Check the configured callback and try again."));
    const token = field("password",{required:true, maxlength:8192, autocomplete:"off", spellcheck:"false", disabled:!c.manual});
    left.append(h("details", {open: !c.oauth}, h("summary", {}, "API / manual connection"),
      para("Paste a Facebook User or Page access token from the configured Meta app. If several Pages are available, choose your Page in CareGrid. Required permissions: pages_manage_posts and pages_read_engagement."),
      h("form",{onSubmit:action(async () => {
        if (!c.manual) return;
        let pageToken = token.value.trim();
        token.value = "";
        let result;
        try { result = await api("social/accounts/manual/", {page_token:pageToken}); }
        finally { pageToken = ""; }
        await refreshAfterWrite(); render();
        message(result.status === "choose" ? "Select an authorized Page and confirm the connection." : "Page verified and connected.");
      })}, label("Facebook User or Page access token",token), h("button",{type:"submit",className:"primary", disabled:!c.manual}, "Verify and connect")),
      !c.manual ? info("Manual connection is unavailable until backend credentials, encryption and secure transport are configured.") : null),
      para("Facebook Pages are supported by the current backend. Instagram and TikTok connectors are not implemented."),
      refreshButton());
    const right = card(title("Connected account and activity"),
      account ? h("div", {}, h("h2", {className:"metric"}, account.name),
        para("Page ID: " + account.page_id), para("Status: " + statusText(account.status)),
        para("Token expiry: " + dateText(account.expires_at)),
        para("Granted permissions: " + (rows(account.permissions).join(", ") || "Not available")),
        para("Messenger: " + (account.messenger_subscribed ? "Subscribed" : "Not subscribed"))) : para("No connected account."),
      account?.connected ? button("Disconnect Page",action(async () => {
        if (!window.confirm("Disconnect the Facebook Page and block pending live work? Existing remote posts are not deleted.")) {message("No changes made.");return;}
        await api("social/accounts/disconnect/",{}); await refreshAfterWrite(); render();message("Facebook Page disconnected.");
      })) : null,
      account?.connected && c.engagement && !account.messenger_subscribed &&
      ["pages_messaging","pages_manage_metadata","pages_show_list"].every(p => rows(account.permissions).includes(p))
        ? button("Subscribe Messenger",action(async () => {
          if (!window.confirm("Enable the configured Messenger webhook for this Page?")) {message("No changes made.");return;}
          await api("social/accounts/messenger/subscribe/",{});await refreshAfterWrite();render();message("Messenger subscription confirmed.");
        })) : null,
      title("Integration readiness"),
      h("ol",{}, [["OAuth",c.oauth],["Manual token",c.manual],["Live publishing",c.publishing],["Viewer engagement",c.engagement],["Live insights",c.insights]].map(([name,on]) => h("li",{},name + ": " + (on ? "Enabled" : "Disabled")))),
      c.redirect_uri ? h("details",{},h("summary",{},"Registered callback"),h("code",{},c.redirect_uri)) : null,
      title("Recent social activity"),
      rows(state.accounts.publications).slice(0,5).map(p => info("Publication " + p.id + " · " + p.mode + " · " + statusText(p.status))),
      rows(state.accounts.exchanges).slice(0,5).map(e => info("Viewer event " + e.id + " · " + statusText(e.status))),
      !rows(state.accounts.publications).length && !rows(state.accounts.exchanges).length ? para("No activity yet.") : null,
      line(button("Review ready video",()=>show(2)),button("Publication queue",()=>show(3)),button("Viewer messages",()=>show(4))));
    stage.replaceChildren(left,right);
  }

  wire();
  async function wire() {
    updateNav();
    try {
      await refreshState();
      const target = state.accounts.configuration.automation_mode || "sandbox";
      if (page === 0 && !qs.has("tab") && rows(state.accounts.ready_runs).some(r => !rows(r.reviewed_modes).includes(target))) page = 2;
      render();
    }
    catch (err) { render(); message("Cannot load the authorized workspace. " + err.message); }
    setInterval(async () => {
      if (document.hidden || busy || loading) return;
      try {
        await refreshState();
        if (!busy && [3,4,5].includes(page) && !stage.contains(document.activeElement)) render();
        // Never interrupt a form or a video being reviewed. If the approval tab
        // was waiting and a new candidate has arrived, prepare it automatically.
        if (!busy && page === 2 && !chosenRun) {
          const target = state.accounts.configuration.automation_mode || "sandbox";
          if (rows(state.accounts.ready_runs).some(r => !rows(r.reviewed_modes).includes(target))) {
            initialReview = true; render();
          }
        }
      } catch (err) {
        if (err.status === 401 || err.status === 403) {
          state = null;
          render();
          message("Session or NGO access expired. Sign in again.");
        }
        pulse.textContent = "Workspace refresh unavailable. Use Refresh data to reconnect.";
      }
    }, 20000);
  }
})();
