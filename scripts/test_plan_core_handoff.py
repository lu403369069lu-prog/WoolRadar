import copy,json,pathlib,unittest
from plan_core_handoff import plan
from report_offer_health import dt
from review_existing_offers import record_hash
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"offers.json").read_text())
REG=json.loads((ROOT/"scripts/public-core-reviews.json").read_text())
AT=dt(DATA["generated_at"]+"T12:00:00Z")
def enc(x):return json.dumps(x).encode()
def run(d=DATA,r=REG,at=AT,dis=None,rec=None):
 return plan(d,enc(r),at,enc(dis) if dis is not None else None,enc(rec) if rec is not None else None)
def first():
 # Fixed synthetic model-API record; only fixture logic, not real provider terms.
 o={"provider":"Baseten","name":"Synthetic handoff logic","amount":"Synthetic USD250","status":"pending","expires_at":None,"evidence":"Synthetic only","evidence_url":"https://www.baseten.co/products/model-apis/","notes":"Synthetic only; no real award","source_type":"official_terms","source_access":"public_source","evidence_date":"2026-12-28","category":"model-api","deadline_at":None,"deadline_source":None,"value_usd":250,"value_basis":"reviewed_credit","claim_route":"reviewed_application","card_requirement":"unknown"}
 r={"provider":o["provider"],"name":o["name"],"record_sha256":record_hash(o),"reviewed_on":"2026-12-28","checks":{k:{"state":"unverified","source":o["evidence_url"],"reason":"Synthetic only"} for k in ("personal_no_company","no_passport","mainland_api","upstream_model","general_api_credit_100")},"vendor":None,"upstream_source":None}
 return {**DATA,"generated_at":"2026-12-28","offers":[o]},{"schema_version":1,"reviews":[r]},dt("2026-12-28T12:00:00Z")
def receipt(x,date="2026-12-28"):
 return {"schema_version":1,"receipts":[{**{k:x[k] for k in ("provider","name","official_source","fingerprint")},"reported_on":date,"receipt_ref":"https://github.com/example/example/issues/1#issuecomment-1"}]}
def disposition(x,state="submitted",date="2026-12-28"):
 return {"schema_version":1,"dispositions":[{**{k:x[k] for k in ("provider","name","official_source")},"state":state,"updated_on":date,"evidence_ref":"https://github.com/example/example/issues/1#issuecomment-1"}]}
class Handoff(unittest.TestCase):
 def test_real_outputs_are_public_review_not_account_confirmation(self):
  x=run();self.assertEqual(x["read_only"],True)
  for r in x["actions"]:
   if "line" in r:
    self.assertIn("https://",r["line"]);self.assertIn("绑卡",r["line"]);self.assertNotIn("\n",r["line"])
    self.assertIn(r["action"],("new_candidate","new_review"))
 def test_unverified_each_line_then_exact_receipt_dedup(self):
  d,r,at=first();x=run(d,r,at)["actions"][0];self.assertEqual(x["action"],"new_review")
  self.assertIn("不是可申推荐",x["line"])
  y=run(d,r,at,rec=receipt(x))["actions"][0];self.assertEqual(y["action"],"unchanged");self.assertNotIn("line",y)
 def test_structured_timestamp_only_not_material_change(self):
  d,r,at=first();x=run(d,r,at)["actions"][0]
  d["generated_at"]=d["offers"][0]["evidence_date"]="2026-12-29";r["reviews"][0]["reviewed_on"]="2026-12-29";r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
  self.assertEqual(run(d,r,dt("2026-12-29T12:00:00Z"),rec=receipt(x))["actions"][0]["action"],"unchanged")
 def test_material_change_reviewed_not_silent(self):
  d,r,at=first();x=run(d,r,at)["actions"][0];d["offers"][0]["notes"]+=" Changed condition"
  r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
  y=run(d,r,at,rec=receipt(x))["actions"][0];self.assertEqual(y["action"],"changed_review");self.assertNotEqual(y["fingerprint"],x["fingerprint"])
 def test_every_explicit_disposition_remains_suppressed(self):
  for v in ("submitted","rejected","abandoned","excluded"):
   d,r,at=first();x=run(d,r,at)["actions"][0];di=disposition(x,v)
   d["offers"][0]["notes"]+=" Revised terms";r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
   y=run(d,r,at,dis=di)["actions"][0];self.assertEqual(y["action"],"suppressed");self.assertNotIn("line",y)
 def test_changed_official_source_conflict(self):
  d,r,at=first();x=run(d,r,at)["actions"][0];d["offers"][0]["evidence_url"]="https://www.baseten.co/updated";r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
  for kwargs in ({"dis":disposition(x)},{"rec":receipt(x)}):
   self.assertEqual(run(d,r,at,**kwargs)["actions"][0]["action"],"identity_conflict")
 def test_missing_or_stale_review_routes_for_source_review_not_board(self):
  d,r,at=first();y=run(d,{"schema_version":1,"reviews":[]},at)["actions"][0]
  self.assertEqual(y["action"],"recheck_source");self.assertNotIn("line",y)
  d,r,at=first();y=run(d,r,dt("2027-01-05T12:00:00Z"))["actions"][0]
  self.assertEqual(y["action"],"recheck_source");self.assertNotIn("line",y)
 def test_private_ledger_fields_rejected(self):
  d,r,at=first();x=run(d,r,at)["actions"][0]
  bad=disposition(x);bad["dispositions"][0]["email"]="synthetic@example.invalid"
  with self.assertRaises(ValueError):run(d,r,at,dis=bad)
  bad=receipt(x);bad["receipts"][0]["receipt_ref"]="https://example.invalid/?token=synthetic"
  with self.assertRaises(ValueError):run(d,r,at,rec=bad)
 def test_future_duplicate_and_invalid_state_refused(self):
  d,r,at=first();x=run(d,r,at)["actions"][0]
  for bad in (disposition(x,date="2026-12-29"),disposition(x,state="unknown")):
   with self.assertRaises(ValueError):run(d,r,at,dis=bad)
  bad=receipt(x);bad["receipts"]*=2
  with self.assertRaises(ValueError):run(d,r,at,rec=bad)
 def test_candidate_and_mismatch_separate(self):
  d,r,at=first();q=r["reviews"][0];q["checks"]={k:{**v,"state":"supported"} for k,v in q["checks"].items()};q["vendor"]="OpenAI";q["upstream_source"]="https://developers.openai.com/api/reference/resources/responses/methods/create"
  self.assertEqual(run(d,r,at)["actions"][0]["action"],"new_candidate")
  q["checks"]["mainland_api"]["state"]="excluded"
  x=run(d,r,at)["actions"][0];self.assertEqual(x["action"],"not_core");self.assertNotIn("line",x)
if __name__=="__main__":unittest.main(verbosity=2)
