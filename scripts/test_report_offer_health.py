import unittest, json, pathlib, tempfile, subprocess, sys
from report_offer_health import health,dt,report
from validate_offers import validate
ROOT=pathlib.Path(__file__).resolve().parents[1]
base={"provider":"Example","name":"Campaign","status":"verified","evidence_date":"2026-12-19","source_type":"first_hand","expires_at":None,"deadline_at":None}
def h(**kw):return health({**base,**kw},dt("2026-12-28T02:52:00Z"))
class T(unittest.TestCase):
 def test_stale(self):self.assertEqual(h()["health"],"recheck_evidence")
 def test_fresh_historical_not_guaranteed(self):self.assertEqual(h(evidence_date="2026-12-28")["health"],"historical_claim_not_current_guarantee")
 def test_fresh_official_not_claimed(self):self.assertEqual(h(status="pending",source_type="official_terms",evidence_date="2026-12-28")["health"],"official_terms_read_not_claimed")
 def test_dead_stays_dead(self):self.assertEqual(h(status="dead",evidence_date="2026-12-28")["health"],"historical_dead")
 def test_unknown_date(self):self.assertEqual(h(evidence_date=None)["health"],"evidence_date_unknown_or_invalid")
 def test_future_date(self):self.assertEqual(h(evidence_date="2026-12-29")["health"],"evidence_date_unknown_or_invalid")
 def test_date_only_boundary(self):
  x={**base,"expires_at":"2026-12-28"}
  self.assertNotEqual(health(x,dt("2026-12-28T23:59:59Z"))["health"],"expired_by_known_deadline")
  self.assertEqual(health(x,dt("2026-12-29T00:00:00Z"))["health"],"expired_by_known_deadline")
 def test_exact_boundary(self):
  x={**base,"expires_at":"2026-12-28","deadline_at":"2026-12-28T02:52:00Z"}
  self.assertTrue(health(x,dt("2026-12-28T02:51:59Z"))["deadline_within_7d"])
  self.assertEqual(health(x,dt("2026-12-28T02:52:00Z"))["health"],"expired_by_known_deadline")
 def test_no_timezone(self):
  with self.assertRaises(ValueError):dt("2026-12-28T00:00:00")
 def test_dead_not_upcoming(self):self.assertFalse(h(status="dead",expires_at="2026-12-29")["deadline_within_7d"])
 def test_recheck_boundary(self):
  self.assertEqual(h(evidence_date="2026-12-21")["health"],"historical_claim_not_current_guarantee")
  self.assertEqual(h(evidence_date="2026-12-20")["health"],"recheck_evidence")
 def test_real_fixture_counts_and_no_mutation(self):
  data=json.loads((ROOT/'scripts/fixtures/offer-health-20261228.json').read_text())
  before=json.dumps(data)
  r=report(data,dt("2026-12-28T03:13:00Z"))
  self.assertEqual(r["summary"],{"historical_dead":4,"official_terms_read_not_claimed":4,"recheck_evidence":3})
  self.assertEqual(json.dumps(data),before)
 def test_expired_still_reportable_but_normal_validator_fails(self):
  data=json.loads((ROOT/'scripts/fixtures/offer-health-20261228.json').read_text())
  now=dt("2027-01-08T00:00:00Z")
  self.assertTrue(validate(data,now.date())[0])
  self.assertEqual(report(data,now)["summary"]["expired_by_known_deadline"],2)
 def test_bad_source_not_excused_by_expiry(self):
  data=json.loads((ROOT/'scripts/fixtures/offer-health-20261228.json').read_text());data["offers"][5]["evidence_url"]="javascript:evil"
  with self.assertRaises(ValueError):report(data,dt("2027-01-08T00:00:00Z"))
 def test_cli_duplicate_json_fail(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp)/"data.json";p.write_text('{"offers":[],"offers":[]}')
   r=subprocess.run([sys.executable,str(ROOT/'scripts/report_offer_health.py'),str(p),"--at","2026-12-28T03:13:00Z"],capture_output=True)
   self.assertNotEqual(r.returncode,0);self.assertIn(b"duplicate JSON key",r.stderr);self.assertNotIn(b"Traceback",r.stderr)
 def test_strict_health_gate_detects_exact_intraday_deadline(self):
  fixture=ROOT/'scripts/fixtures/offer-health-20261228.json'
  # Devin's date-only deadline has passed in both cases; use a copy recording
  # it as dead so the exact Epic boundary can be independently verified.
  data=json.loads(fixture.read_text());next(o for o in data["offers"] if o["provider"]=="Devin")["status"]="dead"
  with tempfile.TemporaryDirectory() as tmp:
   path=pathlib.Path(tmp)/"offers.json";path.write_text(json.dumps(data));before=path.read_bytes()
   for timestamp,expected in [("2027-01-07T15:59:59Z",0),("2027-01-07T16:00:00Z",1)]:
    r=subprocess.run([sys.executable,str(ROOT/'scripts/report_offer_health.py'),str(path),"--at",timestamp,"--fail-unresolved-expiry"],capture_output=True)
    self.assertEqual(r.returncode,expected,r.stderr);self.assertIn("summary",json.loads(r.stdout))
   self.assertEqual(path.read_bytes(),before)
if __name__=="__main__":unittest.main(verbosity=2)
