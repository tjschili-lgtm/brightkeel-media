"""Approval gate + rules helpers for the business machine (pure functions, rows are dicts
shaped like the AI Hub Approvals / Rules Versions tables)."""
import hashlib
from datetime import datetime, timezone

SPEND_OR_EXTERNAL = {"spend", "publish", "email", "permission", "legal", "strategy"}

def _now(now): return now or datetime.now(timezone.utc)
def _ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

def check_approval(rows, business, action_key, spend_usd=0.0, now=None):
    """Return (ok, reason, row). An approval counts only if: matches business+action_key,
    status=approved, approved_by set and not equal to requested_by, not expired, not used,
    and spend within max_spend_usd."""
    for r in rows:
        if r.get("business") != business or r.get("action_key") != action_key:
            continue
        if r.get("status") != "approved": continue
        if not r.get("approved_by"): continue
        if r.get("approved_by") == r.get("requested_by"): continue
        if r.get("used_at"): continue
        if r.get("expires_at") and _ts(r["expires_at"]) <= _now(now): continue
        if spend_usd > float(r.get("max_spend_usd") or 0): continue
        return True, "approved", r
    return False, "no valid approval", None

def needs_approval(category): return category in SPEND_OR_EXTERNAL

def rules_hash(text): return hashlib.sha256(text.encode()).hexdigest()

def active_rules(rows, business):
    """Newest non-superseded version; rollback = new row copying an old text with rollback_of set."""
    v = [r for r in rows if r["business"] == business and r.get("status") == "active"]
    return max(v, key=lambda r: r["version"]) if v else None

def rollback(rows, business, to_version, by):
    old = next(r for r in rows if r["business"] == business and r["version"] == to_version)
    nxt = max(r["version"] for r in rows if r["business"] == business) + 1
    return {"business": business, "version": nxt, "rules_text": old["rules_text"],
            "rules_hash": rules_hash(old["rules_text"]), "status": "active", "created_by": by,
            "rollback_of": to_version, "change_note": f"rollback to v{to_version}"}

def kpis(metrics):
    n = len(metrics); acc = [m for m in metrics if m.get("qa_status") == "pass"]
    cred = sum(float(m.get("credits_used") or 0) for m in metrics)
    return {"jobs": n, "accepted": len(acc),
            "credits_per_accepted": (cred / len(acc)) if acc else None,
            "rework_rate": (sum(1 for m in metrics if (m.get("rework_count") or 0) > 0) / n) if n else None}
