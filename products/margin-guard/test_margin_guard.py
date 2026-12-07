import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decimal import Decimal as D
import margin_guard as M
H = ",".join(M.FIELDS)
AS_OF = "2026-12-07T00:00:00Z"
RES = []
def check(name, cond):
    RES.append(bool(cond)); print(("PASS  " if cond else "FAIL  ") + name)
def row(cid, status="approved", at="2026-12-01T00:00:00Z", cur="USD", price="1000", mat="700", hrs="0", rate="0", sub="0", oth="0", job="J1"):
    return ",".join([cid, job, status, at, cur, price, mat, hrs, rate, sub, oth])
def run(*rows, **kw):
    return M.analyze(H + "\n" + "\n".join(rows) + "\n", AS_OF, **kw)
o = run(row("A"))
r = o["results"][0]
check("price 1000 cost 700 -> 30.00% margin", r["margin_pct"] == D("30.00"))
check("target 40% -> target price 1166.67", r["target_price"] == D("1166.67") and r["margin_status"] == "below target")
o = run(row("B", price="0", mat="100"))
r = o["results"][0]
check("price 0 cost 100 -> loss 100, margin undefined", r["loss"] == D("100.00") and r["margin_pct"] is None and "undefined" in r["margin_status"])
o = run(row("D"), row("D", price="500"), row("E"))
check("duplicate IDs quarantine both, other row processed", [q["change_id"] for q in o["quarantined"]] == ["D", "D"] and len(o["results"]) == 1)
o = run(row("P", status="pending"))
check("pending excluded", len(o["excluded"]) == 1 and not o["results"])
o = run(row("F", at="2026-12-08T00:00:00Z"))
check("future approval excluded", len(o["excluded"]) == 1 and not o["results"])
o = run(row("N", hrs="-1", rate="10"))
check("negative hours rejected", len(o["rejected"]) == 1 and "negative" in o["rejected"][0]["reason"])
o = run(row("X", mat="NaN"), row("Y", mat="inf"))
check("nonfinite rejected", len(o["rejected"]) == 2)
o = run(row("U1"), row("U2", cur="EUR"))
check("mixed currency rejected (second currency)", len(o["results"]) == 1 and "mixed currency" in o["rejected"][0]["reason"])
o = run(row("=cmd|' /C calc'!A0", job="@SUM(1)"))
csvout = M.export_csv(o)
check("formula-like IDs escaped on export", "'=cmd" in csvout and "'@SUM" in csvout and not any(l.startswith("=") for l in csvout.splitlines()))
o = run(row("R", price="10.005", mat="0.004", hrs="1", rate="0.001"))
check("Decimal cents, half-up rounding (10.005 -> 10.01)", o["results"][0]["price"] == D("10.01"))
try:
    M.analyze("a,b\n1,2\n", AS_OF); ok = False
except ValueError:
    ok = True
check("wrong header rejected", ok)
o = run(row("M1", cur="usd"), row("M2", cur="USD"))
check("currency case normalised", len(o["results"]) == 2)
print("RESULT: %d passed, %d failed" % (sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
