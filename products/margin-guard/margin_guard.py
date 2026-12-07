"""Margin Guard v1.1 (synthetic-data engine). Pure standard library, Decimal cents, no network, no macros.

Input CSV header (exact, in order):
change_id,job_id,approval_status,approved_at,currency,price,material_cost,labor_hours,labor_rate,subcontract_cost,other_cost

Per-row outcome: result | excluded (not approved / approved after cutoff) | rejected (invalid) | quarantined (duplicate id).
Not accounting, tax or legal advice. See README.md.

v1.1 changes: currency must be passed explicitly (never inferred); as_of and every approved_at must be timezone-aware
(cutoff inclusive); ids/status/currency normalised (strip, case-fold) before duplicate detection; malformed, missing-column
and extra-column rows rejected; inputs bounded; per-line cent rounding policy; revenue-weighted aggregate; formula-injection
escaping on every exported text field (also after leading whitespace/tab/CR); quarantine/reject report export.
"""
import csv, io
from collections import Counter
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

VERSION = "1.1.0"
FIELDS = ["change_id", "job_id", "approval_status", "approved_at", "currency", "price", "material_cost",
          "labor_hours", "labor_rate", "subcontract_cost", "other_cost"]
MONEY = ["price", "material_cost", "labor_rate", "subcontract_cost", "other_cost"]
MAX_MONEY = Decimal("100000000")   # 100 million per money field
MAX_HOURS = Decimal("1000000")
CENT = Decimal("0.01")
PCT = Decimal("0.01")
_INJECT = ("=", "+", "-", "@")


def cents(x):
    """Half-up rounding to cents. Applied to each cost component line, then to the total; never to display-only values early."""
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_dec(s, name, upper):
    if s is None:
        raise ValueError("%s missing" % name)
    try:
        d = Decimal(str(s).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("%s not a number" % name)
    if not d.is_finite():
        raise ValueError("%s not finite" % name)
    if d < 0:
        raise ValueError("%s negative" % name)
    if d > upper:
        raise ValueError("%s exceeds limit" % name)
    return d


def parse_time(s):
    """ISO 8601, must carry a timezone (Z or offset). Naive timestamps are rejected."""
    t = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("naive timestamp (no timezone)")
    return t


def escape_cell(v):
    """Neutralise spreadsheet formulas, including after leading whitespace, tab, CR or LF."""
    v = "" if v is None else str(v)
    if v.lstrip(" \t\r\n\x0b\x0c")[:1] in _INJECT or v[:1] in ("\t", "\r", "\n"):
        return "'" + v
    return v


def _key(s):
    return (s or "").strip().casefold()


def analyze(csv_text, as_of, currency, target_margin="0.40"):
    if not currency or not str(currency).strip():
        raise ValueError("currency is required (explicit; never inferred)")
    currency = str(currency).strip().upper()
    as_of = parse_time(as_of) if isinstance(as_of, str) else as_of
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    try:
        target = Decimal(str(target_margin))
    except InvalidOperation:
        raise ValueError("target margin not a number")
    if not target.is_finite() or not (Decimal(0) <= target < Decimal(1)):
        raise ValueError("target margin must be >=0 and <1")
    rdr = csv.DictReader(io.StringIO(csv_text, newline=""))
    if rdr.fieldnames is None:
        raise ValueError("empty file")
    hdr = [h.strip() for h in rdr.fieldnames]
    if hdr != FIELDS:
        missing = [f for f in FIELDS if f not in hdr]
        extra = [h for h in hdr if h not in FIELDS]
        raise ValueError("header must be exactly: %s (missing: %s; extra: %s)" % (",".join(FIELDS), missing, extra))
    rdr.fieldnames = hdr
    rows = list(rdr)
    ids = Counter(_key(r.get("change_id")) for r in rows if None not in r and None not in r.values())
    out = {"results": [], "excluded": [], "rejected": [], "quarantined": [], "currency": currency}
    for n, r in enumerate(rows, 2):
        cid = (r.get("change_id") or "").strip()
        base = {"line": n, "change_id": cid, "job_id": (r.get("job_id") or "").strip()}
        if None in r or None in r.values():
            out["rejected"].append(dict(base, reason="malformed row (wrong column count)")); continue
        if not cid:
            out["rejected"].append(dict(base, reason="missing change_id")); continue
        if ids[_key(cid)] > 1:
            out["quarantined"].append(dict(base, reason="duplicate change_id (after trim/case normalisation)")); continue
        if _key(r.get("approval_status")) != "approved":
            out["excluded"].append(dict(base, reason="not approved")); continue
        try:
            at = parse_time(r.get("approved_at") or "")
        except ValueError as e:
            out["rejected"].append(dict(base, reason="approved_at invalid: %s" % e)); continue
        if at > as_of:                       # inclusive cutoff: at == as_of is counted
            out["excluded"].append(dict(base, reason="approved after cutoff")); continue
        cur = (r.get("currency") or "").strip().upper()
        if not cur:
            out["rejected"].append(dict(base, reason="currency missing")); continue
        if cur != currency:
            out["rejected"].append(dict(base, reason="currency %s does not match batch currency %s" % (cur, currency))); continue
        try:
            v = {k: parse_dec(r.get(k), k, MAX_MONEY) for k in MONEY}
            v["labor_hours"] = parse_dec(r.get("labor_hours"), "labor_hours", MAX_HOURS)
        except ValueError as e:
            out["rejected"].append(dict(base, reason=str(e))); continue
        labor = cents(v["labor_hours"] * v["labor_rate"])
        cost = cents(cents(v["material_cost"]) + labor + cents(v["subcontract_cost"]) + cents(v["other_cost"]))
        price = cents(v["price"])
        target_price = cents(cost / (1 - target))
        row = dict(base, currency=cur, price=price, labor=labor, cost=cost, target_price=target_price)
        if price == 0:
            row.update(margin_pct=None, margin_status="undefined (zero revenue)", loss=cost)
        else:
            m = (price - cost) / price
            row.update(margin_pct=(m * 100).quantize(PCT, rounding=ROUND_HALF_UP),
                       margin_status="below target" if m < target else "ok",
                       loss=cost - price if cost > price else Decimal("0.00"))
        out["results"].append(row)
    out["summary"] = summarize(out["results"])
    return out


def summarize(results):
    """Revenue-weighted aggregate: (sum price - sum cost) / sum price. Never an average of row percentages."""
    price = sum((r["price"] for r in results), Decimal("0.00"))
    cost = sum((r["cost"] for r in results), Decimal("0.00"))
    return {"rows": len(results), "total_price": price, "total_cost": cost,
            "aggregate_margin_pct": None if price == 0 else ((price - cost) / price * 100).quantize(PCT, rounding=ROUND_HALF_UP)}


def export_csv(out):
    buf = io.StringIO(newline=""); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["change_id", "job_id", "currency", "price", "labor", "cost", "margin_pct", "status", "loss", "target_price"])
    for r in out["results"]:
        w.writerow([escape_cell(r["change_id"]), escape_cell(r["job_id"]), escape_cell(r["currency"]), r["price"], r["labor"], r["cost"],
                    "" if r["margin_pct"] is None else r["margin_pct"], escape_cell(r["margin_status"]), r["loss"], r["target_price"]])
    return buf.getvalue()


def export_exceptions_csv(out):
    """Quarantined, rejected and excluded rows with reasons. All text escaped."""
    buf = io.StringIO(newline=""); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["outcome", "line", "change_id", "job_id", "reason"])
    for kind in ("quarantined", "rejected", "excluded"):
        for r in out[kind]:
            w.writerow([kind, r["line"], escape_cell(r["change_id"]), escape_cell(r["job_id"]), escape_cell(r["reason"])])
    return buf.getvalue()


def main(argv=None):
    import argparse, sys
    p = argparse.ArgumentParser(description="Margin Guard %s" % VERSION)
    p.add_argument("csv_file"); p.add_argument("--as-of", required=True, help="ISO 8601 with timezone, e.g. 2026-12-01T00:00:00Z")
    p.add_argument("--currency", required=True); p.add_argument("--target", default="0.40")
    p.add_argument("--out", required=True, help="results CSV path"); p.add_argument("--exceptions", required=True, help="exceptions CSV path")
    a = p.parse_args(argv)
    with open(a.csv_file, encoding="utf-8-sig", newline="") as f:
        out = analyze(f.read(), a.as_of, a.currency, a.target)
    with open(a.out, "w", encoding="utf-8", newline="") as f: f.write(export_csv(out))
    with open(a.exceptions, "w", encoding="utf-8", newline="") as f: f.write(export_exceptions_csv(out))
    s = out["summary"]
    print("rows analysed: %d | aggregate margin: %s%% | excluded %d | rejected %d | quarantined %d" % (
        s["rows"], s["aggregate_margin_pct"], len(out["excluded"]), len(out["rejected"]), len(out["quarantined"])))


if __name__ == "__main__":
    main()
