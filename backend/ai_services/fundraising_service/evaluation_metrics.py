"""Low-resource, deterministic campaign evaluation; no network or database writes."""

def rate(n, d):
    return round(n * 100 / d, 2) if d else None


def summarize(pub, exchanges, mode, view_rows, evidence_count, evidence_total):
    statuses = {x["status"]: x["count"] for x in pub}
    events = sum(x["count"] for x in exchanges)
    ex = {}
    intents = {}
    for x in exchanges:
        ex[x["status"]] = ex.get(x["status"], 0) + x["count"]
        intents[x["intent"]] = intents.get(x["intent"], 0) + x["count"]
    confirmed_count = statuses.pop("confirmed", 0)
    replied = ex.get("confirmed_reply", 0) if mode == "live" else ex.get("simulated", 0)
    suggestions = []
    if not (confirmed_count if mode == "live" else statuses.get("simulated", 0)):
        suggestions.append("Complete exact human review and resolve publication issues before measuring audience response.")
    if statuses.get("uncertain") or ex.get("uncertain") or ex.get("sent_without_receipt"):
        suggestions.append("Reconcile uncertain remote writes manually; never replay them automatically.")
    if ex.get("escalated"):
        suggestions.append("Review unresolved questions and improve the human-approved bilingual FAQ.")
    if statuses.get("blocked") or ex.get("blocked"):
        suggestions.append("Investigate authorization, expiry and duplicate suppression; preserve opt-outs.")
    if not events:
        suggestions.append("Gather additional observed engagement before comparing campaign performance.")
    elif intents.get("donate"):
        suggestions.append("Review clarity of the verified donation destination; interest is not a donation.")
    if mode == "live" and not evidence_count:
        suggestions.append("Reconcile settled receipts with the NGO finance records before claiming donation impact.")
    if mode == "live" and (not view_rows or any(x["lifetime_views"] is None for x in view_rows)):
        suggestions.append("Obtain authorized video insights before comparing video plays.")
    if not suggestions:
        suggestions.append("Review measured results and propose a new verified funding cycle; do not modify an approved video.")
    return {
        "mode": mode, "window": "cumulative as observed at snapshot time",
        "publication_status_counts": statuses, "confirmed_live_publications": confirmed_count if mode == "live" else None, "inbound_events": events,
        "event_status_counts": ex, "observed_intents": intents,
        "reply_count": replied, "reply_percent_of_recorded_events": rate(replied, events),
        "facebook_video_insights": view_rows,
        "total_lifetime_video_plays": (sum(x["lifetime_views"] for x in view_rows)
            if view_rows and all(x["lifetime_views"] is not None for x in view_rows) else None),
        "officer_attested_settled_receipts": evidence_count if mode == "live" else None,
        "officer_attested_pkr": format(evidence_total, ".2f") if mode == "live" and evidence_count else None,
        "actual_total_donations": None,
        "attribution_note": "Officer-attested campaign links; not independent payment verification or causal evidence.",
        "recommendations": suggestions,
        "next_cycle": {"status": "proposed_for_human_review", "requires_fresh_verified_gap": True,
                       "automatic_publication": False, "automatic_model_training": False},
    }


def compare(current, previous):
    """Compare cumulative observations only within the same mode."""
    if current.get("mode") != previous.get("mode"):
        return None
    result = {"note": "Cumulative difference between saved snapshots; not causality or unique reach."}
    for key in ("inbound_events", "reply_count", "reply_percent_of_recorded_events",
                "total_lifetime_video_plays", "officer_attested_settled_receipts"):
        a, b = current.get(key), previous.get(key)
        result[key + "_change"] = round(a-b, 2) if type(a) in (int, float) and type(b) in (int, float) else None
    return result
