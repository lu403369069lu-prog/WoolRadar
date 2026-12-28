import copy,json,pathlib,re,unittest
from public_region_reviews import snapshot
from render_offers import update
from review_existing_offers import record_hash
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"offers.json").read_text())
REG=json.loads((ROOT/"scripts/public-region-reviews.json").read_text())
def enc(x):return json.dumps(x).encode()
def fixture():
 # Synthetic current row, fixed clock; genuine provider's exact reviewed path.
 o=copy.deepcopy(json.loads((ROOT/"scripts/fixtures/protocol-20261228.json").read_text())["data"]["offers"][0])
 o.update(provider="DGrid",name="Synthetic grant",evidence_url="https://dgrid.ai/grants")
 d={**DATA,"generated_at":"2026-12-28","offers":[o]}
 r={"provider":"DGrid","name":o["name"],"record_sha256":record_hash(o),"kind":"service_not_listed","reviewed_on":"2026-12-28","source_url":"https://docs.dgrid.ai/ai-gateway/supported-regions","scope":"Supported commercial API location list excludes mainland China; no bypass."}
 return d,{"schema_version":1,"reviews":[r]}
class RegionTests(unittest.TestCase):
 def test_actual_registry_and_embedded_snapshot(self):
  x=snapshot(DATA,enc(REG));html=(ROOT/"index.html").read_text()
  self.assertEqual(json.loads(re.search(r'<script type="application/json" id="region-snapshot">(.*?)</script>',html,re.S)[1]),x)
  self.assertEqual(html.count('class="meta region-constraint"'),len(x["reviews"]))
 def test_exact_review(self):
  d,r=fixture();self.assertEqual(snapshot(d,enc(r)),r)
 def test_changed_offers_and_old_review_drop_pin(self):
  d,r=fixture();d["offers"][0]["notes"]+=" changed";self.assertEqual(snapshot(d,enc(r))["reviews"],[])
  d,r=fixture();d["generated_at"]="2027-01-04";self.assertEqual(snapshot(d,enc(r)),r)
  d["generated_at"]="2027-01-05";self.assertEqual(snapshot(d,enc(r))["reviews"],[])
 def test_dead_pending_below_value_not_ranked(self):
  for field,value in [("status","dead"),("value_usd",99)]:
   d,r=fixture();d["offers"][0][field]=value;r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
   self.assertEqual(snapshot(d,enc(r))["reviews"],[])
 def test_private_or_unverified_rejected(self):
  for field,value in [("source_access","private_record"),("source_type","unverified")]:
   d,r=fixture();d["offers"][0][field]=value;r["reviews"][0]["record_sha256"]=record_hash(d["offers"][0])
   with self.assertRaises(ValueError):snapshot(d,enc(r))
 def test_exact_official_source_and_kind(self):
  for field,value in [("kind","service_unavailable"),("kind","supported"),("source_url","https://docs.dgrid.ai/other"),("source_url","https://docs.dgrid.ai.evil.example/ai-gateway/supported-regions")]:
   d,r=fixture();r["reviews"][0][field]=value
   with self.assertRaises(ValueError):snapshot(d,enc(r))
 def test_bad_row_and_duplicate_json(self):
  d,r=fixture();r["reviews"].append(r["reviews"][0])
  with self.assertRaises(ValueError):snapshot(d,enc(r))
  with self.assertRaises(ValueError):snapshot(d,b'{"schema_version":1,"reviews":[],"reviews":[]}')
 def test_future_review_and_forged_identity(self):
  for field,value in [("reviewed_on","2026-12-29"),("name","different")]:
   d,r=fixture();r["reviews"][0][field]=value
   with self.assertRaises(ValueError):snapshot(d,enc(r))
 def test_static_render_escapes_region_text_and_preserves_script(self):
  d,r=fixture();r["reviews"][0]["scope"]="</script><script>example()</script> &"
  s=snapshot(d,enc(r));out=update((ROOT/"index.html").read_text(),d,regions=s)
  payload=re.search(r'<script type="application/json" id="region-snapshot">(.*?)</script>',out,re.S)[1]
  self.assertEqual(json.loads(payload),s);self.assertNotIn("</script><script>",payload)
  self.assertIn("&lt;/script&gt;&lt;script&gt;example()&lt;/script&gt; &amp;",out)
if __name__=="__main__":unittest.main(verbosity=2)
