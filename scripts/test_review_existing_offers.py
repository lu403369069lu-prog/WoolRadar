import copy,json,pathlib,sys,subprocess,tempfile,unittest,hashlib
from review_existing_offers import stage,record_hash
from report_offer_health import dt
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=(ROOT/'scripts/fixtures/offer-value-20261228.json').read_bytes()
DATA=json.loads(BASE)
def old(provider):return copy.deepcopy(next(o for o in DATA["offers"] if o["provider"]==provider))
def packet(changes,when="2026-12-29T12:00:00Z"):
 return {"base_sha256":hashlib.sha256(BASE).hexdigest(),"reviewed_at":when,"changes":changes}
def common(provider,action):
 o=old(provider);return {"provider":provider,"name":o["name"],"old_sha256":record_hash(o),"action":action,"reason":"Operator reviewed public record"}
def refresh(provider="Keenable"):
 o=old(provider);return {**common(provider,"refresh_public_terms"),"new_evidence":o["evidence"]+" Public terms reread in test fixture.","new_notes":o["notes"],"new_source":o["evidence_url"],"new_amount":o["amount"],"value_usd":o.get("value_usd"),"value_basis":o.get("value_basis"),"expires_at":o["expires_at"],"deadline_at":o["deadline_at"],"deadline_source":o["deadline_source"]}
def run(changes,when="2026-12-29T12:00:00Z",asof=None,hosts=("docs.keenable.ai","docs.devin.ai")):
 return stage(BASE,json.dumps(packet(changes,when)).encode(),dt(asof or when),hosts)
class R(unittest.TestCase):
 def test_refresh_only_public_metadata_preserve_other_records(self):
  payload,r=run([refresh()]);out=json.loads(payload);k=next(i for i,o in enumerate(DATA["offers"]) if o["provider"]=="Keenable")
  self.assertEqual(out["offers"][:k],DATA["offers"][:k]);self.assertEqual(out["offers"][k+1:],DATA["offers"][k+1:]);self.assertEqual(out["offers"][k]["evidence_date"],"2026-12-29");self.assertEqual(out["offers"][k]["status"],"pending");self.assertEqual(r["events"][0]["before"],DATA["offers"][k]);self.assertEqual(r["events"][0]["after"],out["offers"][k])
 def test_no_account_firsthand_rewrite(self):
  with self.assertRaises(ValueError):run([refresh("apikey.casa")])
 def test_dead_never_rewrite(self):
  with self.assertRaises(ValueError):run([refresh("Nebius")])
 def test_deadline_extension_rejected(self):
  c=refresh("Devin");c["expires_at"]="2027-01-04"
  with self.assertRaises(ValueError):run([c])
 def test_unknown_source_host(self):
  c=refresh();c["new_source"]="https://wrong.example/terms"
  with self.assertRaises(ValueError):run([c])
 def test_unreviewed_deadline_host(self):
  c=refresh();c.update(deadline_source="https://bad.example/terms",deadline_at="2027-01-01T00:00:00Z",expires_at="2027-01-01")
  with self.assertRaises(ValueError):run([c])
 def test_future_review(self):
  with self.assertRaises(ValueError):run([refresh()],asof="2026-12-29T11:59:59Z")
 def test_stale_review(self):
  with self.assertRaises(ValueError):run([refresh()],asof="2027-01-06T12:00:01Z")
 def test_wrong_hash(self):
  c=refresh();c["old_sha256"]="0"*64
  with self.assertRaises(ValueError):run([c])
 def test_duplicate_change(self):
  with self.assertRaises(ValueError):run([refresh(),refresh()])
 def test_cannot_fake_new_status(self):
  c=refresh();c["status"]="verified"
  with self.assertRaises(ValueError):run([c])
 def test_close_before_date_only_deadline(self):
  with self.assertRaises(ValueError):run([common("Devin","close_known_deadline")],"2027-01-03T23:59:59Z")
 def test_close_date_only_boundary_preserves_evidence(self):
  payload,r=run([common("Devin","close_known_deadline")],"2027-01-04T00:00:00Z");new=next(o for o in json.loads(payload)["offers"] if o["provider"]=="Devin")
  self.assertEqual(new["status"],"dead");self.assertEqual(new["evidence_date"],old("Devin")["evidence_date"]);self.assertEqual(new["evidence"],old("Devin")["evidence"]);self.assertEqual(r["events"][0]["before"]["status"],"pending")
 def test_close_exact_deadline_must_also_close_other_expired(self):
  with self.assertRaises(ValueError):run([common("Epic Games Store","close_known_deadline")],"2027-01-07T16:00:00Z")
  payload,r=run([common("Devin","close_known_deadline"),common("Epic Games Store","close_known_deadline")],"2027-01-07T16:00:00Z")
  new=json.loads(payload);self.assertEqual(len(r["events"]),2);self.assertEqual(next(o for o in new["offers"] if o["provider"]=="Epic Games Store")["status"],"dead")
 def test_close_exact_before(self):
  with self.assertRaises(ValueError):run([common("Devin","close_known_deadline"),common("Epic Games Store","close_known_deadline")],"2027-01-07T15:59:59Z")
 def test_no_deadline_unknown(self):
  with self.assertRaises(ValueError):run([common("Keenable","close_known_deadline")],"2026-12-29T00:00:00Z")
 def test_base_hash_mismatch(self):
  d=packet([refresh()]);d["base_sha256"]="0"*64
  with self.assertRaises(ValueError):stage(BASE,json.dumps(d).encode(),dt("2026-12-29T12:00:00Z"),["docs.keenable.ai"])
 def test_not_a_renewed_campaign_after_expiry(self):
  with self.assertRaises(ValueError):run([refresh("Devin")],"2027-01-04T00:00:00Z")
 def test_value_recheck_must_be_valid(self):
  c=refresh();c["value_usd"]=False
  with self.assertRaises(ValueError):run([c])
 def test_reason_and_source_cannot_be_missing(self):
  c=refresh();c["reason"]=""; 
  with self.assertRaises(ValueError):run([c])
 def test_same_provider_same_source_conflict(self):
  extra=old("Keenable");extra["name"]="Another campaign";extra["evidence_url"]="https://docs.keenable.ai/other?utm_source=old"
  base=copy.deepcopy(DATA);base["offers"].append(extra);raw=json.dumps(base).encode()
  c=refresh();c["new_source"]="https://docs.keenable.ai/other?utm_source=new"
  p=packet([c]);p["base_sha256"]=hashlib.sha256(raw).hexdigest()
  with self.assertRaisesRegex(ValueError,"duplicate campaign"):stage(raw,json.dumps(p).encode(),dt("2026-12-29T12:00:00Z"),["docs.keenable.ai"])
 def test_no_mutating_base_on_cli_reject(self):
  with tempfile.TemporaryDirectory() as d:
   t=pathlib.Path(d);base=t/"base.json";base.write_bytes(BASE);p=t/"packet.json";p.write_text(json.dumps(packet([refresh()])))
   cmd=[sys.executable,str(ROOT/"scripts/review_existing_offers.py"),"--base",str(base),"--packet",str(p),"--output",str(base),"--receipt",str(t/"receipt.json"),"--as-of","2026-12-29T12:00:00Z","--trusted-host","docs.keenable.ai"]
   r=subprocess.run(cmd,capture_output=True);self.assertNotEqual(r.returncode,0);self.assertEqual(base.read_bytes(),BASE)
 def test_refresh_existing_requirements_must_be_explicit(self):
  d=copy.deepcopy(DATA);o=next(o for o in d["offers"] if o["provider"]=="Keenable");o.update(claim_route="signup",card_requirement="not_required");raw=json.dumps(d).encode()
  c=refresh();c["old_sha256"]=record_hash(o);p=packet([c]);p["base_sha256"]=hashlib.sha256(raw).hexdigest()
  with self.assertRaisesRegex(ValueError,"explicitly reviewed"):stage(raw,json.dumps(p).encode(),dt("2026-12-29T12:00:00Z"),["docs.keenable.ai"])
  c.update(claim_route="signup",card_requirement="unknown");payload,r=stage(raw,json.dumps(p).encode(),dt("2026-12-29T12:00:00Z"),["docs.keenable.ai"])
  self.assertEqual(r["events"][0]["before"]["card_requirement"],"not_required");self.assertEqual(r["events"][0]["after"]["card_requirement"],"unknown")
 def test_refresh_adds_reviewed_pair_only(self):
  c=refresh();c.update(claim_route="account_verification",card_requirement="not_required");p,r=run([c])
  self.assertEqual(r["events"][0]["after"]["claim_route"],"account_verification")
 def test_refresh_rejects_partial_claim_pair(self):
  c=refresh();c["claim_route"]="signup"
  with self.assertRaises(ValueError):run([c])
if __name__=="__main__":unittest.main(verbosity=2)
