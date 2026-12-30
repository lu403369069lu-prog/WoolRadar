#!/usr/bin/env python3
import copy, hashlib, json, pathlib, subprocess, sys, tempfile, unittest
from datetime import date,timedelta
from intake_offers import review,canonical_source
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=(ROOT/'scripts/fixtures/offer-status-20261228.json').read_bytes()
HOLD_RAW=json.loads((ROOT/"scripts/public-candidate-holds.json").read_bytes())
TODAY=max(date(2026,12,28),*(date.fromisoformat(h["reviewed_on"]) for h in HOLD_RAW["holds"]))
sample={"name":"Example grant","provider":"Example Provider","amount":"$200","status":"pending","expires_at":None,"evidence":"Official offer description","evidence_url":"https://example.com/offer","notes":"Review required; not claimed","source_type":"official_terms","source_access":"public_source","evidence_date":str(TODAY),"category":"ai-credits","deadline_at":None,"deadline_source":None}
def packet():
    return {"base_sha256":hashlib.sha256(BASE).hexdigest(),"reviewed_on":str(TODAY),"candidates":[{"offer":copy.deepcopy(sample),"value_usd":200,"value_basis":"direct_credit","review_note":"Official source read; account not tested."}]}
def b(obj):return json.dumps(obj).encode()
def run(d=None):return review(BASE,b(d or packet()),TODAY,["example.com"])
class Intake(unittest.TestCase):
    def reject(self,fn):
        d=packet();fn(d)
        with self.assertRaises((ValueError,TypeError)):run(d)
    def test_append_and_preserve(self):
        result,receipt=run();old=json.loads(BASE);new=json.loads(result)
        self.assertEqual(old["offers"],new["offers"][:-1]);self.assertEqual(new["offers"][-1],{**sample,"value_usd":200,"value_basis":"direct_credit"})
        self.assertEqual(new["generated_at"],str(TODAY));self.assertEqual(receipt["candidate_sha256"],hashlib.sha256(result).hexdigest());self.assertEqual(receipt["status"],"STAGED_NOT_PUBLISHED")
    def test_sha_mismatch(self):self.reject(lambda d:d.update(base_sha256="0"*64))
    def test_future_date(self):self.reject(lambda d:d.update(reviewed_on=str(TODAY+timedelta(days=1))))
    def test_stale_date(self):self.reject(lambda d:d.update(reviewed_on=str(TODAY-timedelta(days=8))))
    def test_missing_review_note(self):self.reject(lambda d:d["candidates"][0].pop("review_note"))
    def test_blank_review_note(self):self.reject(lambda d:d["candidates"][0].update(review_note=" "))
    def test_wrong_evidence_date(self):self.reject(lambda d:d["candidates"][0]["offer"].update(evidence_date=str(TODAY-timedelta(days=1))))
    def test_cannot_promote_verified(self):self.reject(lambda d:d["candidates"][0]["offer"].update(status="verified",source_type="first_hand"))
    def test_cannot_add_dead(self):self.reject(lambda d:d["candidates"][0]["offer"].update(status="dead"))
    def test_unverified_not_official(self):self.reject(lambda d:d["candidates"][0]["offer"].update(source_type="unverified"))
    def test_private_record_not_public(self):self.reject(lambda d:d["candidates"][0]["offer"].update(source_access="private_record"))
    def test_sub100(self):self.reject(lambda d:d["candidates"][0].update(value_usd=99.99))
    def test_number_not_bool(self):self.reject(lambda d:d["candidates"][0].update(value_usd=True))
    def test_huge_integer(self):self.reject(lambda d:d["candidates"][0].update(value_usd=10**1000))
    def test_nan_json(self):
        d=packet();d["candidates"][0]["value_usd"]=float("nan")
        with self.assertRaises(ValueError):run(d)
    def test_no_trusted_hosts(self):
        with self.assertRaises(ValueError):review(BASE,b(packet()),TODAY,[])
    def test_bad_value_basis(self):self.reject(lambda d:d["candidates"][0].update(value_basis="unsubstantiated"))
    def test_already_expired(self):self.reject(lambda d:d["candidates"][0]["offer"].update(expires_at="2026-12-27"))
    def test_host_not_reviewed(self):self.reject(lambda d:d["candidates"][0]["offer"].update(evidence_url="https://evil.example.com/offer"))
    def test_url_credentials(self):self.reject(lambda d:d["candidates"][0]["offer"].update(evidence_url="https://x:pw@example.com/offer"))
    def test_url_control(self):self.reject(lambda d:d["candidates"][0]["offer"].update(evidence_url="https://example.com/\0"))
    def test_exact_deadline_requires_reviewed_host(self):
        self.reject(lambda d:d["candidates"][0]["offer"].update(expires_at="2027-01-01",deadline_at="2027-01-01T00:00:00Z",deadline_source="https://unreviewed.example/terms"))
    def test_duplicate_new_identity(self):self.reject(lambda d:d["candidates"].append(copy.deepcopy(d["candidates"][0])))
    def test_duplicate_normalized_name(self):
        def mutate(d):
            a=copy.deepcopy(d["candidates"][0]);a["offer"].update(name=" example GRANT ",provider="example provider",evidence_url="https://example.com/other");d["candidates"].append(a)
        self.reject(mutate)
    def test_same_source_with_tracker(self):
        def mutate(d):
            a=copy.deepcopy(d["candidates"][0]);a["offer"].update(name="Different title",evidence_url="https://example.com/offer?utm_source=ad");d["candidates"].append(a)
        self.reject(mutate)
    def test_campaign_query_preserved(self):
        self.assertNotEqual(canonical_source("https://example.com/offer?utm_campaign=summer"),canonical_source("https://example.com/offer?utm_campaign=winter"))
    def test_spa_campaign_fragment_preserved(self):
        self.assertNotEqual(canonical_source("https://example.com/#/offer?utm_campaign=summer"),canonical_source("https://example.com/#/offer?utm_campaign=winter"))
        self.assertEqual(canonical_source("https://example.com/#/offer?utm_campaign=same&utm_source=ad"),canonical_source("https://example.com/#/offer?utm_campaign=same&utm_source=mail"))
    def test_spa_route_preserved(self):
        self.assertNotEqual(canonical_source("https://example.com/#/summer"),canonical_source("https://example.com/#/winter"))
    def test_plain_anchor_same_source_for_manual_review(self):
        self.assertEqual(canonical_source("https://example.com/offer#terms"),canonical_source("https://example.com/offer#pricing"))
    def test_repeated_unknown_query_order_not_collapsed(self):
        self.assertNotEqual(canonical_source("https://example.com/offer?a=1&a=2"),canonical_source("https://example.com/offer?a=2&a=1"))
    def test_excluded_provider(self):
        with self.assertRaises(ValueError):review(BASE,b(packet()),TODAY,["example.com"],["EXAMPLE PROVIDER"])
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):review(BASE,b(packet()).replace(b'"reviewed_on":',b'"reviewed_on":"2020-01-01","reviewed_on":',1),TODAY,["example.com"])
    def test_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as td:
            t=pathlib.Path(td);base=t/'base.json';pa=t/'packet.json';base.write_bytes(BASE);pa.write_bytes(b(packet()));receipt=t/'receipt.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/intake_offers.py'),'--base',str(base),'--packet',str(pa),'--output',str(base),'--receipt',str(receipt),'--trusted-host','example.com','--today',str(TODAY)],capture_output=True)
            self.assertNotEqual(r.returncode,0);self.assertEqual(base.read_bytes(),BASE);self.assertFalse(receipt.exists())
    def test_cli_real_positive_and_no_second_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            t=pathlib.Path(td);base=t/'base.json';pa=t/'packet.json';base.write_bytes(BASE);pa.write_bytes(b(packet()));receipt=t/'receipt.json';out=t/'candidate.json'
            cmd=[sys.executable,str(ROOT/'scripts/intake_offers.py'),'--base',str(base),'--packet',str(pa),'--output',str(out),'--receipt',str(receipt),'--trusted-host','example.com','--today',str(TODAY)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0);before=out.read_bytes();self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0);self.assertEqual(out.read_bytes(),before)
    def test_claim_fields_in_new_record_and_receipt(self):
        d=packet();d["candidates"][0]["offer"].update(claim_route="signup",card_requirement="not_required")
        result,r=run(d);o=json.loads(result)["offers"][-1]
        self.assertEqual(o["claim_route"],"signup");self.assertEqual(o["card_requirement"],"not_required")
        self.assertEqual(r["new_records"][0]["claim_route"],"signup");self.assertEqual(r["new_records"][0]["card_requirement"],"not_required")
    def test_claim_pair_rejects_partial_metadata(self):self.reject(lambda d:d["candidates"][0]["offer"].update(claim_route="signup"))
    def test_claim_pair_rejects_unknown_enum(self):self.reject(lambda d:d["candidates"][0]["offer"].update(claim_route="signup",card_requirement="guaranteed"))
    def test_typical_value_reference_survives_exact_intake(self):
        d=packet();d["candidates"][0].update(value_basis="typical_lower_reference",value_usd=1000)
        result,r=run(d);self.assertEqual(json.loads(result)["offers"][-1]["value_basis"],"typical_lower_reference")
        self.assertEqual(r["new_records"][0]["value_basis"],"typical_lower_reference")
if __name__=="__main__":unittest.main(verbosity=2)
