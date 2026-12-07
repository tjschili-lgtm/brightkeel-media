import sys, os, io, csv, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decimal import Decimal as D
import margin_guard as M

H = ",".join(M.FIELDS)
AS_OF = "2026-12-07T00:00:00Z"


def row(cid, status="approved", at="2026-12-01T00:00:00Z", cur="USD", price="1000", mat="700", hrs="0", rate="0", sub="0", oth="0", job="J1"):
    return ",".join([cid, job, status, at, cur, price, mat, hrs, rate, sub, oth])


def run(*rows, **kw):
    kw.setdefault("currency", "USD")
    as_of = kw.pop("as_of", AS_OF)
    return M.analyze(H + "\n" + "\n".join(rows) + "\n", as_of, **kw)


class Core(unittest.TestCase):
    def test_margin_30(self):
        r = run(row("A"))["results"][0]
        self.assertEqual(r["margin_pct"], D("30.00"))
    def test_target_price(self):
        r = run(row("A"))["results"][0]
        self.assertEqual(r["target_price"], D("1166.67")); self.assertEqual(r["margin_status"], "below target")
    def test_zero_revenue(self):
        r = run(row("B", price="0", mat="100"))["results"][0]
        self.assertEqual(r["loss"], D("100.00")); self.assertIsNone(r["margin_pct"]); self.assertIn("undefined", r["margin_status"])
    def test_loss_negative_margin(self):
        r = run(row("L", price="100", mat="150"))["results"][0]
        self.assertEqual(r["margin_pct"], D("-50.00")); self.assertEqual(r["loss"], D("50.00"))
    def test_cost_formula(self):
        r = run(row("C", price="2000", mat="100", hrs="10", rate="50", sub="200", oth="25"))["results"][0]
        self.assertEqual(r["cost"], D("825.00")); self.assertEqual(r["labor"], D("500.00"))
    def test_pending_and_future_excluded(self):
        o = run(row("P", status="pending"), row("F", at="2026-12-08T00:00:00Z"))
        self.assertEqual(len(o["excluded"]), 2); self.assertEqual(o["results"], [])
    def test_status_normalised(self):
        self.assertEqual(len(run(row("S", status="  APPROVED "))["results"]), 1)


class Cutoff(unittest.TestCase):
    def test_inclusive_equality(self):
        self.assertEqual(len(run(row("E", at="2026-12-07T00:00:00Z"))["results"]), 1)
    def test_one_second_after_excluded(self):
        self.assertEqual(len(run(row("E", at="2026-12-07T00:00:01Z"))["excluded"]), 1)
    def test_offset_aware_compare(self):
        # 2026-12-06T16:00-08:00 == 2026-12-07T00:00Z -> inclusive
        self.assertEqual(len(run(row("T", at="2026-12-06T16:00:00-08:00"))["results"]), 1)
    def test_naive_row_timestamp_rejected(self):
        o = run(row("N", at="2026-12-01T00:00:00"))
        self.assertEqual(len(o["rejected"]), 1); self.assertIn("naive", o["rejected"][0]["reason"])
    def test_naive_as_of_rejected(self):
        with self.assertRaises(ValueError): run(row("N"), as_of="2026-12-07T00:00:00")
    def test_bad_timestamp_rejected(self):
        self.assertEqual(len(run(row("N", at="yesterday"))["rejected"]), 1)


class Currency(unittest.TestCase):
    def test_currency_required(self):
        with self.assertRaises(TypeError): M.analyze(H + "\n" + row("A") + "\n", AS_OF)
        with self.assertRaises(ValueError): run(row("A"), currency="")
    def test_mismatch_rejected_not_inferred(self):
        o = run(row("A", cur="EUR"), row("B"))
        self.assertEqual([r["change_id"] for r in o["rejected"]], ["A"]); self.assertEqual([r["change_id"] for r in o["results"]], ["B"])
    def test_case_normalised(self):
        self.assertEqual(len(run(row("A", cur="usd"))["results"]), 1)
    def test_missing_currency_rejected(self):
        self.assertEqual(len(run(row("A", cur=""))["rejected"]), 1)


class Duplicates(unittest.TestCase):
    def test_duplicate_quarantines_both(self):
        o = run(row("D"), row("D"), row("OK"))
        self.assertEqual(len(o["quarantined"]), 2); self.assertEqual(len(o["results"]), 1)
    def test_whitespace_case_collision(self):
        o = run(row("ab-1"), row("  AB-1 "))
        self.assertEqual(len(o["quarantined"]), 2)
    def test_duplicate_across_jobs(self):
        o = run(row("X", job="J1"), row("X", job="J2"))
        self.assertEqual(len(o["quarantined"]), 2)


class Validation(unittest.TestCase):
    def test_negative_rejected(self):
        for k in ("hrs", "rate", "mat", "sub", "oth", "price"):
            o = run(row("N", **{k: "-1"})); self.assertEqual(len(o["rejected"]), 1, k)
    def test_nonfinite_rejected(self):
        for bad in ("NaN", "inf", "-Infinity"):
            self.assertEqual(len(run(row("N", hrs=bad))["rejected"]), 1, bad)
    def test_non_numeric_rejected(self):
        self.assertEqual(len(run(row("N", mat="abc"))["rejected"]), 1)
    def test_huge_bounded(self):
        self.assertEqual(len(run(row("H", price="1e30"))["rejected"]), 1)
        self.assertEqual(len(run(row("H", hrs="9999999"))["rejected"]), 1)
    def test_empty_numeric_rejected(self):
        self.assertEqual(len(run(row("E", mat=""))["rejected"]), 1)
    def test_target_bounds(self):
        for t in ("-0.1", "1", "1.5", "NaN", "x"):
            with self.assertRaises(ValueError): run(row("A"), target_margin=t)
        run(row("A"), target_margin="0"); run(row("A"), target_margin="0.999")
    def test_missing_change_id(self):
        self.assertEqual(len(run(row(""))["rejected"]), 1)


class Structure(unittest.TestCase):
    def test_missing_column(self):
        with self.assertRaises(ValueError) as c: M.analyze(",".join(M.FIELDS[:-1]) + "\nA\n", AS_OF, "USD")
        self.assertIn("other_cost", str(c.exception))
    def test_extra_column(self):
        with self.assertRaises(ValueError): M.analyze(H + ",notes\n" + row("A") + ",x\n", AS_OF, "USD")
    def test_wrong_order(self):
        with self.assertRaises(ValueError): M.analyze(",".join(reversed(M.FIELDS)) + "\n", AS_OF, "USD")
    def test_short_row_rejected(self):
        o = M.analyze(H + "\nA,J1,approved\n" + row("B") + "\n", AS_OF, "USD")
        self.assertEqual(len(o["rejected"]), 1); self.assertEqual(len(o["results"]), 1)
    def test_long_row_rejected(self):
        o = M.analyze(H + "\n" + row("A") + ",extra\n", AS_OF, "USD")
        self.assertEqual(len(o["rejected"]), 1)
    def test_empty_file(self):
        with self.assertRaises(ValueError): M.analyze("", AS_OF, "USD")
    def test_quoted_commas_and_utf8(self):
        o = run(row('"A,1"', job='"Café, Müller"'))
        r = o["results"][0]; self.assertEqual(r["change_id"], "A,1"); self.assertEqual(r["job_id"], "Café, Müller")
        back = list(csv.reader(io.StringIO(M.export_csv(o))))
        self.assertEqual(back[1][0], "A,1"); self.assertEqual(back[1][1], "Café, Müller")


class Rounding(unittest.TestCase):
    def test_half_up_line(self):
        # 0.5 h * 1.01 = 0.505 -> 0.51 (half-up), not banker's 0.50
        r = run(row("R", price="100", mat="0", hrs="0.5", rate="1.01"))["results"][0]
        self.assertEqual(r["labor"], D("0.51")); self.assertEqual(r["cost"], D("0.51"))
    def test_total_is_sum_of_rounded_lines(self):
        r = run(row("R", price="100", mat="0.005", hrs="0.5", rate="1.01", sub="0.005", oth="0.005"))["results"][0]
        self.assertEqual(r["cost"], D("0.54"))   # 0.01 + 0.51 + 0.01 + 0.01
    def test_margin_rounded_only_at_output(self):
        r = run(row("R", price="3", mat="1"))["results"][0]
        self.assertEqual(r["margin_pct"], D("66.67"))


class Aggregate(unittest.TestCase):
    def test_revenue_weighted_not_mean(self):
        # row1: 1000 price/500 cost = 50%; row2: 100 price/90 cost = 10%. mean=30%, weighted = (1100-590)/1100 = 46.36%
        o = run(row("A", price="1000", mat="500"), row("B", price="100", mat="90"))
        self.assertEqual(o["summary"]["aggregate_margin_pct"], D("46.36"))
        self.assertEqual(o["summary"]["total_price"], D("1100.00")); self.assertEqual(o["summary"]["total_cost"], D("590.00"))
    def test_aggregate_zero_revenue_undefined(self):
        self.assertIsNone(run(row("A", price="0", mat="5"))["summary"]["aggregate_margin_pct"])
    def test_aggregate_empty(self):
        o = run(row("A", status="pending")); self.assertEqual(o["summary"]["rows"], 0); self.assertIsNone(o["summary"]["aggregate_margin_pct"])


class Injection(unittest.TestCase):
    PAY = ["=1+1", "+1", "-1", "@SUM(A1)", " =1+1", "\t=1+1", "\r=1+1", "  @x", "\n=1"]
    def test_escape_cell(self):
        for p in self.PAY:
            self.assertTrue(M.escape_cell(p).startswith("'"), repr(p))
        self.assertEqual(M.escape_cell("A1"), "A1"); self.assertEqual(M.escape_cell(None), "")
    def test_results_export_fields(self):
        o = run(row('" =cmd"', job='"@x"'))
        rows = list(csv.reader(io.StringIO(M.export_csv(o))))
        self.assertTrue(rows[1][0].startswith("'")); self.assertTrue(rows[1][1].startswith("'"))
    def test_exception_report_escaped(self):
        o = run(row('"=bad"'), row('"=bad"'), row('"-neg"', hrs="-1"))
        rows = list(csv.reader(io.StringIO(M.export_exceptions_csv(o))))
        for r in rows[1:]:
            self.assertTrue(r[2].startswith("'"), r)
    def test_every_exported_cell_safe(self):
        o = run(row('"=A"'), row('"+B"', job='"-C"', cur="usd"))
        for fn in (M.export_csv, M.export_exceptions_csv):
            for r in list(csv.reader(io.StringIO(fn(o))))[1:]:
                for cell in r:
                    self.assertNotIn(cell.lstrip(" \t\r\n")[:1], ("=", "+", "@") if not cell.replace(".", "").replace("-", "").isdigit() else ())


class Repeatable(unittest.TestCase):
    def test_deterministic(self):
        a = M.export_csv(run(row("A"), row("B", price="500", mat="450"))); b = M.export_csv(run(row("A"), row("B", price="500", mat="450")))
        self.assertEqual(a, b)


class CLI(unittest.TestCase):
    def test_sample_matches_expected(self):
        here = os.path.dirname(os.path.abspath(__file__)); d = tempfile.mkdtemp()
        out, exc = os.path.join(d, "o.csv"), os.path.join(d, "e.csv")
        M.main([os.path.join(here, "sample_input.csv"), "--as-of", "2026-12-07T00:00:00Z", "--currency", "USD", "--out", out, "--exceptions", exc])
        def rd(path):
            with open(path, newline="") as f: return f.read()
        self.assertEqual(rd(out), rd(os.path.join(here, "expected_output.csv")))
        self.assertEqual(rd(exc), rd(os.path.join(here, "expected_exceptions.csv")))


if __name__ == "__main__":
    unittest.main(verbosity=1)
