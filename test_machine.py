import json, os, subprocess, sys, tempfile, shutil, unittest
from gate import *
NOW = datetime(2026, 12, 6, 21, 0, tzinfo=timezone.utc)
def ap(**k):
    d = dict(business="media", action_key="publish:ep1", status="approved", requested_by="claude",
             approved_by="ted", expires_at="2026-12-07T00:00:00Z", used_at="", max_spend_usd=0)
    d.update(k); return d
class T(unittest.TestCase):
    def ok(self, rows, **k): return check_approval(rows, "media", "publish:ep1", now=NOW, **k)[0]
    def test_valid(self): self.assertTrue(self.ok([ap()]))
    def test_pending(self): self.assertFalse(self.ok([ap(status="pending")]))
    def test_self_approval(self): self.assertFalse(self.ok([ap(approved_by="claude")]))
    def test_no_approver(self): self.assertFalse(self.ok([ap(approved_by="")]))
    def test_expired(self): self.assertFalse(self.ok([ap(expires_at="2026-12-06T20:00:00Z")]))
    def test_used(self): self.assertFalse(self.ok([ap(used_at="2026-12-06T20:30:00Z")]))
    def test_spend_cap(self): self.assertFalse(self.ok([ap(max_spend_usd=5)], spend_usd=6)); self.assertTrue(self.ok([ap(max_spend_usd=5)], spend_usd=4))
    def test_wrong_business(self): self.assertFalse(check_approval([ap(business="riverview")], "media", "publish:ep1", now=NOW)[0])
    def test_category(self): self.assertTrue(needs_approval("spend")); self.assertFalse(needs_approval("render"))
    def test_rollback(self):
        v1 = {"business": "media", "version": 1, "rules_text": "A", "status": "active"}
        v2 = {"business": "media", "version": 2, "rules_text": "B", "status": "active"}
        rb = rollback([v1, v2], "media", 1, "claude")
        self.assertEqual((rb["version"], rb["rollback_of"], rb["rules_text"]), (3, 1, "A"))
        self.assertEqual(active_rules([v1, v2, rb], "media")["version"], 3)
    def test_kpis(self):
        k = kpis([{"qa_status": "pass", "credits_used": 100}, {"qa_status": "fail", "credits_used": 50, "rework_count": 1}])
        self.assertEqual(k["credits_per_accepted"], 150); self.assertEqual(k["rework_rate"], 0.5)
    def test_qa_detects_tamper(self):
        d = tempfile.mkdtemp()
        try:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=2", os.path.join(d, "a.mp3")], check=True)
            h = __import__("hashlib").sha256(open(os.path.join(d, "a.mp3"), "rb").read()).hexdigest()
            json.dump({"job": "t", "final": "a.mp3", "sha256": h}, open(os.path.join(d, "report.json"), "w"))
            self.assertEqual(subprocess.run([sys.executable, "-I", "qa_verify.py", d], capture_output=True).returncode, 0)
            open(os.path.join(d, "a.mp3"), "ab").write(b"x")
            self.assertEqual(subprocess.run([sys.executable, "-I", "qa_verify.py", d], capture_output=True).returncode, 1)
        finally: shutil.rmtree(d)
    def _render(self, d, vf, dur, vol=1.0):
        subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i",f"color=c=black:s=1080x1920:d={dur}:r=30",
                        "-f","lavfi","-i",f"sine=f=440:d={dur}","-af",f"volume={vol}","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",
                        os.path.join(d,"v.mp4")],check=True)
        h = __import__("hashlib").sha256(open(os.path.join(d,"v.mp4"),"rb").read()).hexdigest()
        json.dump({"job":"t","final":"v.mp4","sha256":h}, open(os.path.join(d,"report.json"),"w"))
    def _qa(self, d, *a):
        r = subprocess.run([sys.executable,"-I","qa_verify.py",d,*a],capture_output=True,text=True)
        return r.returncode, json.loads(r.stdout)
    def test_studio_gate(self):
        d = tempfile.mkdtemp()
        try:
            self._render(d, None, 8, 0.3)      # tone at -10 dBFS-ish: loud vs -14 target but test tolerance
            rc, out = self._qa(d, "--studio", "--lufs", "-14", "--lufs-tol", "30")
            self.assertEqual(rc, 0, out)
            self.assertIn("lufs", out)
            rc, out = self._qa(d, "--studio", "--lufs", "-40", "--lufs-tol", "1")   # wrong loudness fails
            self.assertEqual(rc, 1); self.assertTrue(any("loudness" in e for e in out["errors"]))
            rc, out = self._qa(d, "--studio", "--lufs", "-14", "--lufs-tol", "30", "--max-dur", "5")  # too long
            self.assertEqual(rc, 1); self.assertTrue(any("over" in e for e in out["errors"]))
            rc, out = self._qa(d, "--studio", "--lufs", "-14", "--lufs-tol", "30", "--min-dur", "20")  # too short
            self.assertEqual(rc, 1)
        finally: shutil.rmtree(d)
    def test_safe_zone_and_unchecked(self):
        d = tempfile.mkdtemp()
        try:
            self._render(d, None, 8, 0.3)
            ok = {"scenes":[{"start":0,"end":4,"captionBox":{"x":100,"y":900,"w":800,"h":200}},{"start":4,"end":8}]}
            bad = {"scenes":[{"start":0,"end":4,"captionBox":{"x":100,"y":1700,"w":800,"h":150}}]}
            json.dump(ok, open(os.path.join(d,"ok.json"),"w")); json.dump(bad, open(os.path.join(d,"bad.json"),"w"))
            base = ["--studio","--lufs","-14","--lufs-tol","30"]
            rc, out = self._qa(d, *base, "--spec", os.path.join(d,"ok.json"))
            self.assertEqual(rc, 0, out); self.assertEqual(out["safe_zone_unchecked_scenes"], 1)
            rc, out = self._qa(d, *base, "--spec", os.path.join(d,"bad.json"))
            self.assertEqual(rc, 1); self.assertTrue(any("safe zone" in e for e in out["errors"]))
        finally: shutil.rmtree(d)
if __name__ == "__main__": unittest.main()
