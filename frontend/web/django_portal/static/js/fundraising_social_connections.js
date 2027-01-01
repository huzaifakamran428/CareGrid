/* NGO-only social panel. Never inject provider text as HTML or persist a token. */
(() => {
  "use strict";
  const root = document.getElementById("cg-social-connections");
  if (!root) return;
  const $ = id => document.getElementById("cg-social-" + id);
  const base = "/api/mobile/v1/fundraising/";
  const csrf = document.querySelector("#fundraising-csrf input[name=csrfmiddlewaretoken]");
  const msg = text => { $("message").textContent = text; };
  let state = null, review = null, busy = false, flowId = null;
  const buttonIds = ["oauth", "disconnect", "messenger", "manual-button", "confirm",
    "preview", "approve", "reject", "refresh"];
  function syncButtons() {
    for (const id of buttonIds) $(id).disabled = busy;
    const c = state?.configuration || {};
    $("oauth").disabled ||= !c.oauth;
    $("manual-button").disabled ||= !c.manual;
    $("disconnect").disabled ||= !state?.account || state.account.status === "disconnected";
    $("messenger").disabled ||= !c.engagement || !state?.account?.connected ||
      state.account.messenger_subscribed || !["pages_messaging","pages_manage_metadata","pages_show_list"].every(p => state.account.permissions.includes(p));
    $("confirm").disabled ||= !flowId || !$("page").value;
    $("preview").disabled ||= !$("run").value;
    $("approve").disabled ||= !review || !$("reviewed").checked;
    $("reject").disabled ||= !review || !$("reviewed").checked;
  }
  async function request(path, body) {
    const opts = {credentials: "same-origin", cache: "no-store", headers: {"Accept": "application/json"}};
    if (body !== undefined) {
      opts.method = "POST";
      opts.headers["Content-Type"] = "application/json";
      opts.headers["X-CSRFToken"] = csrf?.value || "";
      opts.body = JSON.stringify(body);
    }
    const response = await fetch(base + path, opts);
    let data;
    try { data = await response.json(); } catch { throw new Error("Please sign in again or check the server."); }
    if (!response.ok) {
      const detail = data?.detail ?? (Array.isArray(data) ? data.join(" ") : "Request failed. Check the server and permissions.");
      throw new Error(typeof detail === "string" ? detail : "Request failed.");
    }
    return data;
  }
  function action(fn) {
    return async event => {
      event?.preventDefault();
      if (busy) return;
      busy = true; syncButtons(); msg("Working…");
      try { await fn(); } catch (err) { msg(err instanceof Error ? err.message : "Request failed."); }
      finally { busy = false; syncButtons(); }
    };
  }
  function option(select, value, label) {
    const opt = document.createElement("option");
    opt.value = value; opt.textContent = label; select.append(opt);
  }
  function appendText(container, text) {
    const el = document.createElement("p");
    el.className = "small mb-2";
    el.textContent = text;
    container.append(el); return el;
  }
  function resetReview() {
    review = null;
    $("review").hidden = true;
    $("reviewed").checked = false;
    $("reason").value = "";
    $("video").removeAttribute("src");
    $("video").load();
    syncButtons();
  }
  function updateLanguages() {
    const run = state?.ready_runs.find(r => String(r.id) === $("run").value);
    const selected = $("lang").value;
    $("lang").replaceChildren();
    for (const lang of (run?.languages || [])) option($("lang"), lang, lang === "ur" ? "Urdu" : "English");
    if ([...$("lang").options].some(o => o.value === selected)) $("lang").value = selected;
  }
  async function refresh() {
    state = await request("social/accounts/");
    const a = state.account, c = state.configuration;
    $("account").textContent = a ? a.name + " · Page " + a.page_id + " · " + a.status +
      (a.messenger_subscribed ? " · Messenger enabled" : "") +
      (a.expires_at ? " · Credential expires " + new Date(a.expires_at).toLocaleString() : "") : "No Page connected.";
    $("config").textContent = "Manual connection: " + (c.manual ? "available" : "not configured") +
      " · OAuth: " + (c.oauth ? "available" : "not configured") +
      " · Live publishing: " + (c.publishing ? "enabled" : "disabled") +
      " · Engagement: " + (c.engagement ? "enabled" : "disabled") +
      " · Insights: " + (c.insights ? "enabled" : "disabled") +
      (c.redirect_uri ? " · Callback: " + c.redirect_uri : "") +
      " · Requested permissions: " + c.permissions.join(", ") +
      (a?.permissions?.length ? " · Granted: " + a.permissions.join(", ") : "");
    flowId = null; $("page").replaceChildren();
    const flow = state.flows.find(f => f.status === "choose" && f.pages.length);
    $("choose").hidden = !flow;
    if (flow) {
      flowId = flow.id;
      for (const page of flow.pages) option($("page"), page.page_id, page.name + " (" + page.page_id + ")");
    }
    const selected = $("run").value;
    $("run").replaceChildren();
    option($("run"), "", state.ready_runs.length ? "Select a ready candidate" : "No ready candidates");
    for (const run of state.ready_runs) option($("run"), String(run.id), "Run #" + run.id + " · PKR " + run.amount);
    const targetMode = c.automation_mode || "sandbox";
    const pending = state.ready_runs.filter(r => !r.reviewed_modes?.includes(targetMode));
    if (selected && pending.some(r => String(r.id) === selected)) $("run").value = selected;
    else if (pending.length) $("run").value = String(pending[0].id);
    $("mode").value = targetMode;
    updateLanguages();
    $("mode").querySelector('[value="live"]').disabled = !c.publishing || !a || !["connected","legacy"].includes(a.status);
    if ($("mode").selectedOptions[0]?.disabled) $("mode").value = "sandbox";
    const pubs = $("publications"); pubs.replaceChildren();
    if (!state.publications.length) appendText(pubs, "No publications yet.");
    for (const p of state.publications) {
      const row = appendText(pubs, "#" + p.id + " · " + p.language.toUpperCase() + " · " + p.mode +
        " · " + p.status + " · " + new Date(p.scheduled_for).toLocaleString() +
        (p.receipt_id ? " · receipt " + p.receipt_id : "") + (p.last_error ? " · " + p.last_error : ""));
      if (p.status === "queued") {
        const cancel = document.createElement("button");
        cancel.type = "button"; cancel.className = "btn btn-sm btn-cg-outline ms-2"; cancel.textContent = "Cancel";
        cancel.addEventListener("click", action(async () => {
          if (!window.confirm("Cancel this queued publication?")) { msg("No changes made."); return; }
          await request("social/publications/" + p.id + "/cancel/", {}); await refresh(); msg("Publication cancelled.");
        }));
        row.append(cancel);
      }
    }
    const exchanges = $("exchanges"); exchanges.replaceChildren();
    if (!state.exchanges.length) appendText(exchanges, "No viewer events yet.");
    for (const e of state.exchanges) appendText(exchanges, "#" + e.id + " · " + e.channel + " · " + e.intent +
      " · " + e.status + (e.reply ? " · " + e.reply : "") + (e.status === "escalated" ? " · Human follow-up in Page inbox" : ""));
    const evals = $("evaluations"); evals.replaceChildren();
    if (!state.evaluations.length) appendText(evals, "No evaluations yet. The enabled supervisor records daily snapshots.");
    for (const e of state.evaluations) {
      const o = e.observations;
      appendText(evals, "Run #" + e.run_id + " · " + e.mode + " · " + new Date(e.created_at).toLocaleString() +
        " · events " + o.inbound_events + " · replies " + o.reply_count +
        " · lifetime plays " + (o.total_lifetime_video_plays ?? "unavailable") +
        " · attested receipts PKR " + (o.officer_attested_pkr ?? "unavailable"));
      for (const recommendation of (o.recommendations || [])) appendText(evals, recommendation);
    }
    syncButtons();
  }
  $("refresh").addEventListener("click", action(async () => { resetReview(); await refresh(); if (!await autoPreview()) msg("Activity refreshed."); }));
  $("oauth").addEventListener("click", action(async () => {
    const result = await request("social/accounts/oauth/start/", {});
    const url = new URL(result.authorization_url);
    if (url.protocol !== "https:" || url.hostname !== "www.facebook.com" || url.port || url.username || url.password ||
        !/^\/v\d{1,2}\.\d\/dialog\/oauth$/.test(url.pathname)) throw new Error("Invalid authorization destination.");
    window.location.assign(url.href);
  }));
  $("confirm").addEventListener("click", action(async () => {
    await request(state.configuration.manual ? "social/accounts/manual/confirm/" : "social/accounts/oauth/confirm/", {flow_id: flowId, page_id: $("page").value});
    resetReview(); await refresh(); msg("Facebook Page connected.");
  }));
  $("manual").addEventListener("submit", action(async () => {
    const token = $("token").value; $("token").value = "";
    const result = await request("social/accounts/manual/", {page_token: token});
    resetReview(); await refresh(); msg(result.status === "choose" ? "Select your Page and confirm." : "Page verified and connected.");
  }));
  $("disconnect").addEventListener("click", action(async () => {
    if (!window.confirm("Disconnect and block queued live posts/replies? Already-sent posts remain on Facebook.")) { msg("No changes made."); return; }
    await request("social/accounts/disconnect/", {});
    resetReview(); await refresh(); msg("Disconnected. Existing Facebook posts were not deleted.");
  }));
  $("messenger").addEventListener("click", action(async () => {
    await request("social/accounts/messenger/subscribe/", {});
    await refresh(); msg("Meta confirmed the Page subscription.");
  }));
  for (const id of ["run", "lang", "mode", "when"]) $(id).addEventListener("change", () => {
    if (id === "run") updateLanguages();
    resetReview();
  });
  $("reviewed").addEventListener("change", syncButtons);
  $("page").addEventListener("change", syncButtons);
  function setLocalDate(date) {
    $("when").value = new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  setLocalDate(new Date(Date.now() + 2 * 60 * 1000));
  function displayReview(run, pack) {
    const lang = pack.language, mode = pack.mode;
    $("lang").value = lang; $("mode").value = mode;
    setLocalDate(new Date(pack.scheduled_for));
    review = {run, language: lang, mode, scheduled_for: pack.scheduled_for, expected_digest: pack.package_digest};
    const src = base + "agent/runs/" + run + "/" + lang + ".mp4";
    $("video").src = src; $("video-link").href = src;
    $("package").textContent = "Mode: " + mode + "\nPage: " + pack.page_id + "\nSchedule: " + new Date(pack.scheduled_for).toLocaleString() +
      "\nCaption: " + pack.caption + "\nDonation destination: " + (pack.destination || "None") + "\nReview digest: " + pack.package_digest;
    $("review").hidden = false; msg("Review the exact video and details, then approve. Publication is automatic.");
  }
  async function autoPreview() {
    const run = $("run").value;
    const candidate = state?.ready_runs.find(r => String(r.id) === run);
    if (!candidate || candidate.reviewed_modes?.includes(state.configuration.automation_mode)) return false;
    // Do not silently switch a configured live review to sandbox on failure.
    const pack = await request("social/runs/" + run + "/review/");
    displayReview(run, pack);
    return true;
  }
  $("preview").addEventListener("click", action(async () => {
    resetReview();
    const run = $("run").value, lang = $("lang").value, mode = $("mode").value;
    const date = new Date($("when").value);
    if (!run || !lang || !Number.isFinite(date.getTime())) throw new Error("Select a candidate, language and schedule.");
    const scheduled = date.toISOString();
    const qs = new URLSearchParams({language: lang, mode, scheduled_for: scheduled});
    const pack = await request("social/runs/" + run + "/review/?" + qs.toString());
    displayReview(run, pack);
  }));
  for (const [id, decision] of [["approve","approved"], ["reject","rejected"]]) {
    $(id).addEventListener("click", action(async () => {
      if (!review || !$("reviewed").checked) throw new Error("Review and confirm the package first.");
      const {run, ...payload} = review;
      const reason = $("reason").value.trim();
      if (decision === "rejected" && !reason) throw new Error("Provide a rejection reason.");
      await request("social/runs/" + run + "/review/", {...payload, decision, confirmed: true, reason});
      resetReview(); await refresh(); msg(decision === "approved" ? "Approved and queued for automatic processing." : "Video rejected.");
    }));
  }
  action(async () => {
    await refresh();
    const result = new URLSearchParams(window.location.search).get("social_connection");
    if (result === "choose") msg("Select and confirm your Facebook Page.");
    else if (result === "failed") msg("Connection not completed. Check the session and app permissions, then try again.");
    else if (!await autoPreview()) msg("Activity loaded.");
  })();
})();
