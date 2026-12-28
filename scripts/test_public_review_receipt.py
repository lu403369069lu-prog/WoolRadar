import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from report_offer_health import dt
from public_review_receipt import make, reduce_probe, canonical, digest
from probe_public_sources import report, PAGE_LIMIT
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
    def test_actual_shape_mixed_full_and_prefix_is_not_terms_coverage(self):
        raw=changed(lambda r:r["items"][1].update(fingerprint_kind="bounded_prefix_sha256",bytes_hashed=PAGE_LIMIT))
        c=build("schedule",raw)["liveness"]["coverage"]
        self.assertEqual(c,{"due_records":2,"selected_records":2,"not_selected_records":0,"robots_only_records":0,"reported_page_attempt_records":2,"full_response_fingerprint_records":1,"bounded_prefix_fingerprint_records":1,"page_attempt_no_fingerprint_records":0,"terms_verified_records":0,"account_verified_records":0})
    def test_skips_and_failures_covered_but_not_success(self):
        def mutate(r):
            r["items"][0].update(result="robots_disallows_no_page_request",page_http_status=None,page_fingerprint=None,fingerprint_kind=None,bytes_hashed=0)
            r["items"][1].update(result="page_not_readable_unknown_no_retry",page_http_status=503,page_fingerprint=None,fingerprint_kind=None,bytes_hashed=0)
        c=build("schedule",changed(mutate))["liveness"]["coverage"]
        self.assertEqual((c["robots_only_records"],c["reported_page_attempt_records"],c["page_attempt_no_fingerprint_records"],c["full_response_fingerprint_records"]), (1,1,1,0))
        self.assertEqual(c["terms_verified_records"],0)
    def test_unselected_due_record_visible_in_coverage(self):
        d=copy.deepcopy(DATA)
        d["offers"][-1]["expires_at"]="2026-12-30"
        b=canonical(d);raw=canonical(report(b,WATCH,AT,True,fake))
        c=reduce_probe(raw,b,WATCH,AT)["coverage"]
        self.assertEqual((c["due_records"],c["selected_records"],c["not_selected_records"]),(3,2,1))
    def test_robot_policy_classification_requires_valid_http_and_no_page(self):
        for kind in ("robots_disallows_no_page_request","robots_pacing_requires_manual_review_no_page_request"):
            raw=changed(lambda r:r["items"][0].update(result=kind,robots_http_status=404,page_http_status=None,page_fingerprint=None,fingerprint_kind=None,bytes_hashed=0))
            with self.assertRaisesRegex(ValueError,"parsed robots rule"):build("schedule",raw)
    def test_probe_cannot_self_certify_coverage(self):
        with self.assertRaisesRegex(ValueError,"invalid scheduled probe envelope"):
            build("schedule",changed(lambda r:r.update(coverage={"terms_verified_records":2})))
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
