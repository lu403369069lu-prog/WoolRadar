import copy, io, json, re, shutil, stat, tempfile, unittest, warnings, zipfile
from pathlib import Path
from test_public_review_receipt import FIXROOT, RAW, AT
from public_review_receipt import make,canonical,digest,INPUTS,NETWORK
from verify_public_review_bundle import verify,Rejected,EXTRA,WORKFLOW,PROBE,UPLOAD,RECEIPT,LIVENESS,MAX_MEMBER,sha1_blob
ROOT=Path(__file__).resolve().parents[1]
HEAD="a"*40;BASE="b"*40;TREE="c"*40;MERGE="d"*40
def archive(entries):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            for name,raw in entries:z.writestr(name,raw)
    return stream.getvalue()
class Bundle(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        shutil.copytree(FIXROOT,self.root,dirs_exist_ok=True)
        for path in EXTRA:
            dst=self.root/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/path,dst)
    def sample(self,event="pull_request"):
        sha=MERGE if event=="pull_request" else HEAD
        probe=canonical(RAW) if event in NETWORK else None
        doc=make(self.root,AT,event,sha,TREE,"123",1,probe)
        entries=[(RECEIPT,canonical(doc))]
        if probe:entries.append((LIVENESS,probe))
        z=archive(entries)
        steps=[{"name":n,"status":"completed","conclusion":"skipped" if n==PROBE and event not in NETWORK else "success"} for n in re.findall(r"^      - name: ([^\n]+)$",(self.root/WORKFLOW).read_text(),re.M)]
        steps.append({"name":"Complete job","status":"completed","conclusion":"success"})
        obs={"schema_version":1,"repository":"synthetic/example","observed_at":"2026-12-28T07:05:00Z",
          "run":{"id":123,"head_sha":HEAD,"event":event,"attempt":1,"name":"Offers validation","status":"completed","conclusion":"success"},
          "job":{"id":456,"run_id":123,"name":"validate","status":"completed","conclusion":"success","steps":steps},
          "artifact":{"id":789,"run_id":123,"head_sha":HEAD,"name":"woolradar-public-review-123-1","size":len(z),"digest":"sha256:"+digest(z),"created_at":"2026-12-28T07:00:02Z","expires_at":"2027-01-04T07:00:02Z","expired":False},
          "checkout":{"sha":sha,"tree":TREE,"parents":[BASE,HEAD] if event=="pull_request" else [BASE],"base_sha":BASE if event=="pull_request" else None,"as_of":AT.isoformat()},
          "source_blobs":{p:sha1_blob((self.root/p).read_bytes()) for p in INPUTS+EXTRA}}
        return obs,z,entries
    def run_verify(self,obs,z):return verify(self.root,z,canonical(obs))
    def rejects(self,obs,z,code):
        with self.assertRaisesRegex(Rejected,code):self.run_verify(obs,z)
    def new_archive(self,obs,entries):
        z=archive(entries);obs["artifact"].update(size=len(z),digest="sha256:"+digest(z));return z
    def test_valid_pr(self):
        o,z,_=self.sample();r=self.run_verify(o,z);self.assertEqual(r["state"],"observed_host_success_and_public_artifact_consistent");self.assertEqual(r["checkout_sha"],MERGE);self.assertEqual(r["liveness_state"],"not_requested_for_this_event")
    def test_valid_push(self):
        o,z,_=self.sample("push");self.assertEqual(self.run_verify(o,z)["checkout_sha"],HEAD)
    def test_schedule_and_manual_with_fixture_transport(self):
        for event in NETWORK:
            o,z,_=self.sample(event);self.assertEqual(self.run_verify(o,z)["liveness_state"],"bounded_observation_recorded_not_availability")
    def test_independent_network_coverage_propagated_and_tamper_rejected(self):
        o,z,e=self.sample("schedule");r=self.run_verify(o,z)
        self.assertEqual(r["liveness_coverage"]["full_response_fingerprint_records"],2)
        self.assertEqual(r["liveness_coverage"]["terms_verified_records"],0)
        self.assertEqual(r["liveness_coverage"]["account_verified_records"],0)
        forged=json.loads(e[0][1]);forged["liveness"]["coverage"]["terms_verified_records"]=2
        z=self.new_archive(o,[(RECEIPT,canonical(forged)),e[1]])
        self.rejects(o,z,"receipt_recompute_mismatch")
    def test_pr_does_not_claim_live_coverage(self):
        o,z,_=self.sample();self.assertNotIn("liveness_coverage",self.run_verify(o,z))
    def test_trigger_is_not_terminal(self):
        o,z,_=self.sample();o["run"].update(status="queued",conclusion=None);self.rejects(o,z,"run_not_success")
    def test_failed_job_with_existing_zip(self):
        o,z,_=self.sample();o["job"]["conclusion"]="failure";self.rejects(o,z,"job_not_success")
    def test_missing_upload_step(self):
        o,z,_=self.sample();o["job"]["steps"]=[x for x in o["job"]["steps"] if x["name"]!=UPLOAD];self.rejects(o,z,"required_step")
    def test_missing_ordinary_test_is_not_all_green(self):
        o,z,_=self.sample();o["job"]["steps"]=[x for x in o["job"]["steps"] if x["name"]!="Strict core API credits screen regression"];self.rejects(o,z,"workflow_step_coverage")
    def test_skipped_ordinary_test_rejected(self):
        o,z,_=self.sample();next(x for x in o["job"]["steps"] if x["name"]=="Strict core API credits screen regression")["conclusion"]="skipped";self.rejects(o,z,"workflow_step_coverage")
    def test_duplicate_step(self):
        o,z,_=self.sample();o["job"]["steps"].append(o["job"]["steps"][0]);self.rejects(o,z,"duplicate_step")
    def test_artifact_wrong_run_and_attempt(self):
        for k,v in (("run_id",124),("name","woolradar-public-review-123-2"),("head_sha",BASE)):
            o,z,_=self.sample();o["artifact"][k]=v;self.rejects(o,z,"artifact_identity")
    def test_artifact_expired_and_reordered_time(self):
        o,z,_=self.sample();o["artifact"]["expired"]=True;self.rejects(o,z,"artifact_digest_or_expiry")
        o,z,_=self.sample();o["artifact"]["created_at"]="2026-12-28T06:00:00Z";self.rejects(o,z,"artifact_time_order")
    def test_wrong_actual_checkout_parent(self):
        o,z,_=self.sample();o["checkout"]["parents"]=[BASE];self.rejects(o,z,"pr_checkout_parents")
    def test_push_checkout_must_equal_head(self):
        o,z,_=self.sample("push");o["checkout"]["sha"]=MERGE;self.rejects(o,z,"checkout_head_mismatch")
    def test_blob_mismatch(self):
        o,z,_=self.sample();(self.root/"offers.json").write_bytes(b"changed");self.rejects(o,z,"source_blob_mismatch")
    def test_loaded_module_must_match_observed_source(self):
        o,z,_=self.sample();p="scripts/public_core_review.py";(self.root/p).write_bytes(b"# different producer");o["source_blobs"][p]=sha1_blob((self.root/p).read_bytes());self.rejects(o,z,"verifier_module_mismatch")
    def test_archive_digest(self):
        o,z,_=self.sample();o["artifact"]["digest"]="sha256:"+"0"*64;self.rejects(o,z,"zip_digest_mismatch")
    def test_archive_extra_or_duplicate_or_traversal(self):
        for name in ("other.txt",RECEIPT,"../public-review-receipt.json",LIVENESS):
            o,z,e=self.sample();z=self.new_archive(o,e+[(name,b"extra")]);self.rejects(o,z,"zip_member_scope")
    def test_symlink_member(self):
        o,z,e=self.sample();i=zipfile.ZipInfo(RECEIPT);i.create_system=3;i.external_attr=(stat.S_IFLNK|0o777)<<16;z=self.new_archive(o,[(i,b"not a regular file")]);self.rejects(o,z,"zip_member_type")
    def test_oversized_member_even_small_zip(self):
        o,z,e=self.sample();z=self.new_archive(o,[(RECEIPT,b"x"*(MAX_MEMBER+1))]);self.rejects(o,z,"zip_member_size")
    def test_wrong_receipt_even_if_zip_digest_matches(self):
        o,z,e=self.sample();d=json.loads(e[0][1]);d["run"]["attempt"]=True;z=self.new_archive(o,[(RECEIPT,canonical(d))]);self.rejects(o,z,"receipt_recompute_mismatch")
    def test_missing_schedule_liveness_member(self):
        o,z,e=self.sample("schedule");z=self.new_archive(o,e[:1]);self.rejects(o,z,"zip_member_scope")
    def test_no_forged_availability_from_schedule_probe(self):
        o,z,e=self.sample("schedule");p=json.loads(e[1][1]);p["items"][0]["availability"]="verified";z=self.new_archive(o,[e[0],(LIVENESS,canonical(p))])
        with self.assertRaises(ValueError):self.run_verify(o,z)
if __name__=="__main__":unittest.main(verbosity=2)
