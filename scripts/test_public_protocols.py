import copy,hashlib,json,pathlib,re,unittest
from public_protocols import snapshot
from render_offers import update
ROOT=pathlib.Path(__file__).resolve().parents[1]
FIX=json.loads((ROOT/"scripts/fixtures/protocol-20261228.json").read_text())
def enc(x):return json.dumps(x).encode()
def run(data=None,reg=None):return snapshot(FIX["data"] if data is None else data,enc(FIX["registry"] if reg is None else reg))
class ProtocolTests(unittest.TestCase):
    def test_exact_pins(self):self.assertEqual(run(),FIX["registry"])
    def test_changed_record_removes_pin(self):
        d=copy.deepcopy(FIX["data"]);d["offers"][0]["notes"]+=" changed"
        out=run(d);self.assertEqual(len(out["protocols"]),6)
    def test_duplicate_rejected(self):
        r=copy.deepcopy(FIX["registry"]);r["protocols"].append(r["protocols"][0])
        with self.assertRaises(ValueError):run(reg=r)
    def test_private_never_rendered(self):
        d=copy.deepcopy(FIX["data"]);d["offers"][0]["source_access"]="private_record"
        with self.assertRaises(ValueError):run(d)
    def test_official_source_hosts_only(self):
        for url in ("https://evil.example","https://docs.inference.net@evil.example/","http://docs.inference.net","javascript:alert(1)"):
            r=copy.deepcopy(FIX["registry"]);r["protocols"][0]["source_url"]=url
            with self.assertRaises(ValueError):run(reg=r)
    def test_future_bad_date(self):
        for date in ("2026-12-29","2026-02-30","bad"):
            r=copy.deepcopy(FIX["registry"]);r["protocols"][0]["reviewed_on"]=date
            with self.assertRaises(ValueError):run(reg=r)
    def test_stale_evidence_removed(self):
        d=copy.deepcopy(FIX["data"]);d["generated_at"]="2027-01-05";self.assertEqual(run(d)["protocols"],[])
    def test_under_threshold_and_expired_pin_removed(self):
        for field,value in [("value_usd",99),("status","dead"),("category","other")]:
            d=copy.deepcopy(FIX["data"]);d["offers"][0][field]=value
            self.assertEqual(len(run(d)["protocols"]),6)
    def test_unknown_level_invalid(self):
        r=copy.deepcopy(FIX["registry"]);r["protocols"][0]["level"]="tested"
        with self.assertRaises(ValueError):run(reg=r)
    def test_escape_embedded_script(self):
        s=copy.deepcopy(FIX["registry"]);s["protocols"][0]["scope"]="</script><script>alert(1)</script>&"
        protocol=run(reg=s)
        html=update((ROOT/"index.html").read_text(),FIX["data"],protocols=protocol)
        extracted=re.search(r'<script type="application/json" id="protocol-snapshot">(.*?)</script>',html,re.S)[1]
        self.assertEqual(json.loads(extracted),protocol)
        self.assertNotIn("</script><script>",extracted)
    def test_script_cache_key_matches_exact_bytes(self):
        h=(ROOT/"index.html").read_text();digest=hashlib.sha256((ROOT/"offer-status.js").read_bytes()).hexdigest()
        self.assertIn('src="offer-status.js?v='+digest+'"',h)
        d2="0"*64 if digest!="0"*64 else "1"*64
        new=update(h,FIX["data"],script_sha256=d2)
        self.assertIn('src="offer-status.js?v='+d2+'"',new)
        self.assertNotIn('src="offer-status.js?v='+digest+'"',new)
    def test_cache_key_missing_duplicate_or_bad_digest_fails(self):
        h=(ROOT/"index.html").read_text()
        with self.assertRaises(ValueError):update(h,FIX["data"],script_sha256="invalid")
        for changed in (re.sub(r'<script src="offer-status\.js[^"]*"></script>',"",h),h+'<script src="offer-status.js"></script>'):
            with self.assertRaises(ValueError):update(changed,FIX["data"],script_sha256="1"*64)
    def test_categories_not_entitlement(self):
        a=run()["protocols"]
        self.assertEqual(sum(x["level"]=="codex_guide" for x in a),3)
        self.assertEqual(sum(x["level"]=="responses_endpoint" for x in a),2)
        self.assertEqual(sum(x["level"]=="native_responses" for x in a),2)
if __name__=="__main__":unittest.main(verbosity=2)
