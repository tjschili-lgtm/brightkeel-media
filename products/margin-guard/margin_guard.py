"""Margin Guard (synthetic-data engine). Pure standard library, Decimal cents.
Input CSV fields: change_id,job_id,approval_status,approved_at,currency,price,material_cost,
labor_hours,labor_rate,subcontract_cost,other_cost
Outcome per row: result | excluded (pending / future approval) | rejected (invalid) | quarantined (duplicate id)."""
import csv, io
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

FIELDS = ["change_id", "job_id", "approval_status", "approved_at", "currency", "price", "material_cost",
          "labor_hours", "labor_rate", "subcontract_cost", "other_cost"]
MONEY = ["price", "material_cost", "labor_rate", "subcontract_cost", "other_cost"]
CENT = Decimal("0.01")


def cents(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_dec(s, name):
    try:
        d = Decimal(str(s).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("%s not a number" % name)
    if not d.is_finite():
        raise ValueError("%s not finite" % name)
    if d < 0:
        raise ValueError("%s negative" % name)
    return d


def parse_time(s):
    t = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def escape_cell(v):
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def analyze(csv_text, as_of, target_margin="0.40", currency=None):
    as_of = parse_time(as_of) if isinstance(as_of, str) else as_of
    target = Decimal(str(target_margin))
    if not (Decimal(0) <= target < Decimal(1)):
        raise ValueError("target margin must be >=0 and <1")
    rdr = csv.DictReader(io.StringIO(csv_text))
    if rdr.fieldnames is None or [h.strip() for h in rdr.fieldnames] != FIELDS:
        raise ValueError("header must be exactly: " + ",".join(FIELDS))
    rows = list(rdr)
    ids = Counter((r.get("change_id") or "").strip() for r in rows)
    out = {"results": [], "excluded": [], "rejected": [], "quarantined": []}
    approved_currency = currency
    for n, r in enumerate(rows, 2):
        cid = (r.get("change_id") or "").strip()
        base = {"line": n, "change_id": cid, "job_id": (r.get("job_id") or "").strip()}
        if not cid:
            out["rejected"].append(dict(base, reason="missing change_id")); continue
        if ids[cid] > 1:
            out["quarantined"].append(dict(base, reason="duplicate change_id")); continue
        if (r.get("approval_status") or "").strip().lower() != "approved":
            out["excluded"].append(dict(base, reason="not approved")); continue
        try:
            at = parse_time(r.get("approved_at") or "")
        except ValueError:
            out["rejected"].append(dict(base, reason="approved_at invalid")); continue
        if at > as_of:
            out["excluded"].append(dict(base, reason="approved after cutoff")); continue
        cur = (r.get("currency") or "").strip().upper()
        if not cur:
            out["rejected"].append(dict(base, reason="currency missing")); continue
        try:
            v = {k: parse_dec(r.get(k), k) for k in MONEY + ["labor_hours"]}
        except ValueError as e:
            out["rejected"].append(dict(base, reason=str(e))); continue
        if approved_currency is None:
            approved_currency = cur
        if cur != approved_currency:
            out["rejected"].append(dict(base, reason="mixed currency (%s vs %s)" % (cur, approved_currency))); continue
        cost = cents(v["material_cost"] + v["labor_hours"] * v["labor_rate"] + v["subcontract_cost"] + v["other_cost"])
        price = cents(v["price"])
        row = dict(base, currency=cur, price=price, cost=cost)
        if price == 0:
            row.update(margin_pct=None, margin_status="undefined (zero revenue)", loss=cost, target_price=cents(cost / (1 - target)))
        else:
            row.update(margin_pct=(((price - cost) / price) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                       margin_status="below target" if (price - cost) / price < target else "ok", loss=cost - price if cost > price else Decimal("0.00"),
                       target_price=cents(cost / (1 - target)))
        out["results"].append(row)
    return out


def export_csv(out):
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["change_id", "job_id", "currency", "price", "cost", "margin_pct", "status", "loss", "target_price"])
    for r in out["results"]:
        w.writerow([escape_cell(r["change_id"]), escape_cell(r["job_id"]), r["currency"], r["price"], r["cost"],
                    "" if r["margin_pct"] is None else r["margin_pct"], r["margin_status"], r["loss"], r["target_price"]])
    return buf.getvalue()
