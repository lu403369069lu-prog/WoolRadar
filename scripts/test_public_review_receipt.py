import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from report_offer_health import dt
from public_review_receipt import make, reduce_probe, canonical, digest
from probe_public_sources import report
ROOT=Path(__file__).resolve().parents[1]
AT=dt("2026-12-28T07:00:00Z")
# Freeze fixture clock/data independent of future live catalogue changes.
DATA=json.loads((ROOT/"scripts/fixtures/applicant-route-20261228.json").read_bytes())["catalogue"]
DATA["offers"]=[o for o in DATA["offers"] if o["provider"] in ("Replit","Devin")]
DATA["offers"].append({"provider":"Baseten","name":"SYNTHETIC receipt gate only","amount":"Synthetic USD 250","status":"pending","expires_at":None,"evidence":"Synthetic only","evidence_url":"https://www.baseten.co/products/model-apis/","notes":"Synthetic only; not a real record","source_type":"official_terms","source_access":"public_source","evidence_date":"2026-12-28","category":"model-api","deadline_at":None,"deadline_source":None,"value_usd":250,"value_basis":"reviewed_credit","claim_route":"reviewed_application","card_requirement":"unknown"})
BASE=canonical(DATA)
WATCH=canonical({"schema_version":1,"watch":[]})
FIXTURE=tempfile.TemporaryDirectory()
FIXROOT=Path(FIXTURE.name)
(FIXROOT/"scripts").mkdir()
for rel,data in {"offers.json":BASE,"scripts/public-source-watch.json":WATCH,"scripts/public-core-reviews.json":canonical({"schema_version":1,"reviews":[]}),"index.html":b"synthetic index","offer-status.js":b"synthetic script"}.items():
    (FIXROOT/rel).write_bytes(data)
def fake(url,limit):
    return (200,"text/plain",b"User-agent: *\nDisallow:\n",False) if url.endswith("/robots.txt") else (200,"text/html",b"FAKE-PUBLIC-PAGE-BODY",False)
RAW=report(BASE,WATCH,AT,True,fake)
def build(event="pull_request",probe=None,at=AT):return make(FIXROOT,at,event,"a"*40,"b"*40,"123",1,probe)
def changed(mut):
    r=copy.deepcopy(RAW);mut(r);return canonical(r)
class Tests(unittest.TestCase):
    def test_pr_public_only(self):
        r=build();self.assertEqual(r["state"],"public_review_artifact_generated_not_job_or_delivery_verified");self.assertEqual(r["liveness"],{"state":"not_requested_for_this_event"})
        self.assertEqual(r["core"]["catalogue_count"],sum(r["core"]["counts"].values())+r["core"]["outside_core_or_nonpublic"]);self.assertEqual(r["input_sha256"]["offers.json"],digest(BASE))
        self.assertNotIn("offers",r);self.assertNotIn("records",r["core"]);self.assertEqual(r["core"]["counts"]["unverified"],1)
    def test_scheduled_real_shape_using_mock_transport(self):
        r=build("schedule",canonical(RAW));p=r["liveness"];self.assertEqual(p["state"],"bounded_observation_recorded_not_availability");self.assertEqual(p["selected_count"],len(p["items"]));self.assertGreater(p["selected_count"],0)
        self.assertTrue(all(x["availability"]=="not_verified" for x in p["items"]));self.assertNotIn("FAKE-PUBLIC-PAGE-BODY",json.dumps(r))
    def test_scheduled_missing_output(self):
        with self.assertRaises(ValueError):build("schedule")
        with self.assertRaises(ValueError):build("workflow_dispatch")
    def test_pr_push_prohibit_network_report(self):
        for event in ("push","pull_request"):
            with self.assertRaises(ValueError):build(event,canonical(RAW))
    def test_stale_and_mismatched_digest(self):
        for k,v in (("as_of","2026-12-27T07:00:00+00:00"),("catalogue_sha256","a"*64),("watch_sha256","a"*64)):
            with self.assertRaises(ValueError):build("schedule",changed(lambda r:r.update({k:v})))
    def test_missing_or_duplicate_row(self):
        for mut in (lambda r:r["items"].pop(),lambda r:r["items"].append(r["items"][0]),lambda r:r["items"][0].update(public_document="https://example.test/")):
            with self.assertRaises(ValueError):build("schedule",changed(mut))
    def test_official_terms_not_inferred(self):
        with self.assertRaises(ValueError):build("schedule",changed(lambda r:r["items"][0].update(availability="verified")))
    def test_unknown_no_fingerprint(self):
        with self.assertRaises(ValueError):build("schedule",changed(lambda r:r["items"][0].update(result="page_not_readable_unknown_no_retry")))
    def test_reject_extra_private_field(self):
        with self.assertRaises(ValueError):build("schedule",changed(lambda r:r["items"][0].update(extra="placeholder@example.test")))
    def test_probe_note_not_copied_from_untrusted_input(self):
        with self.assertRaises(ValueError):build("schedule",changed(lambda r:r.update(note="placeholder@example.test")))
    def test_no_false_claim_from_empty_due(self):
        # No due items is valid only if recomputed official queue agrees;
        # forged zero count with current nonempty due is rejected.
        with self.assertRaises(ValueError):build("schedule",changed(lambda r:r.update(items=[],selected_count=0)))
    def test_invalid_identity(self):
        for event,sha,tree,run_id,attempt in (("unknown","a"*40,"b"*40,"123",1),("push","not-a-sha","b"*40,"123",1),("push","a"*40,"b"*40,"x",1),("push","a"*40,"b"*40,"123",True)):
            with self.assertRaises(ValueError):make(FIXROOT,AT,event,sha,tree,run_id,attempt)
    def test_cli_write_check_no_overwrite_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"receipt.json"
            args=[sys.executable,str(ROOT/"scripts/public_review_receipt.py"),"--root",str(FIXROOT),"--at",AT.isoformat(),"--event","push","--sha","a"*40,"--tree","b"*40,"--run-id","123","--attempt","1","--output",str(out)]
            run=lambda a:subprocess.run(a,capture_output=True)
            self.assertEqual(run(args).returncode,0);original=out.read_bytes();self.assertEqual(run(args+["--check"]).returncode,0);self.assertNotEqual(run(args).returncode,0);self.assertEqual(out.read_bytes(),original)
            r=json.loads(original);r["run"]["run_id"]="456";out.write_bytes(canonical(r));self.assertNotEqual(run(args+["--check"]).returncode,0)
            r=json.loads(original);r["run"]["attempt"]=True;out.write_bytes(canonical(r));self.assertNotEqual(run(args+["--check"]).returncode,0)
if __name__=="__main__":unittest.main(verbosity=2)
