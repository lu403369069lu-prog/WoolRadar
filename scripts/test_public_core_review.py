import copy,json,pathlib,re,unittest
from public_core_review import screen,DIMENSIONS
from report_offer_health import dt
from review_existing_offers import record_hash
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"offers.json").read_text())
REG=json.loads((ROOT/"scripts/public-core-reviews.json").read_text())
AT=dt("2026-12-28T07:00:00Z")
def enc(x):return json.dumps(x).encode()
def run(d,r,at=AT):return screen(d,enc(r),at)
def synthetic():
    # Synthetic dimension assertions exercise logic only. NOT a real Baseten
    # award, positive region review, KYC policy, or model access confirmation.
    o={"provider":"Baseten","name":"SYNTHETIC eligibility gate only","amount":"Synthetic USD 250","status":"pending","expires_at":None,"evidence":"Synthetic only","evidence_url":"https://www.baseten.co/products/model-apis/","notes":"Synthetic only; not a real record","source_type":"official_terms","source_access":"public_source","evidence_date":"2026-12-28","category":"model-api","deadline_at":None,"deadline_source":None,"value_usd":250,"value_basis":"reviewed_credit","claim_route":"reviewed_application","card_requirement":"unknown"}
    d={**DATA,"generated_at":"2026-12-28","offers":[o]}
    r={"provider":o["provider"],"name":o["name"],"record_sha256":record_hash(o),"reviewed_on":"2026-12-28",
       "checks":{k:{"state":"supported","source":o["evidence_url"],"reason":"Synthetic only; not a real offer assertion."} for k in DIMENSIONS},
       "vendor":"OpenAI","upstream_source":"https://developers.openai.com/api/reference/resources/responses/methods/create"}
    return d,{"schema_version":1,"reviews":[r]}
def one(d,r,at=AT):return run(d,r,at)["records"][0]
class Core(unittest.TestCase):
    def test_embedded_public_snapshot_matches_exact_screen_and_excludes_stale(self):
        from render_offers import core_snapshot,update
        h=(ROOT/"index.html").read_text()
        payload=json.loads(re.search(r'<script type="application/json" id="core-snapshot">(.*?)</script>',h,re.S)[1])
        self.assertEqual(payload,core_snapshot(DATA,enc(REG)))
        d,reg=synthetic();d["offers"][0]["notes"]+=" changed"
        self.assertEqual(core_snapshot(d,enc(reg))["reviews"],[])
        d,reg=synthetic();reg["reviews"][0]["checks"]["mainland_api"]["reason"]="</script><script>synthetic()</script> &"
        snapshot=core_snapshot(d,enc(reg)); rendered=update(h,d,cores=snapshot)
        escaped=re.search(r'<script type="application/json" id="core-snapshot">(.*?)</script>',rendered,re.S)[1]
        self.assertEqual(json.loads(escaped),snapshot);self.assertNotIn("</script><script>",escaped)

    def test_real_catalogue_no_fabricated_match(self):
        at=dt(DATA["generated_at"]+"T12:00:00Z");report=run(DATA,REG,at)
        self.assertEqual(report["total"],len(DATA["offers"]))
        self.assertEqual(report["outside_core_or_nonpublic"]+len(report["records"]),report["total"])
        for x in report["records"]:
            if x["screen"]=="public_terms_candidate":
                self.assertEqual(set(x["checks"]),set(DIMENSIONS));self.assertTrue(all(y["state"]=="supported" for y in x["checks"].values()))
                self.assertIn(x["vendor"],{"OpenAI","Anthropic","Google"});self.assertTrue(x["upstream_source"])
                self.assertIn(x["value_basis"],{"direct_credit","reviewed_credit"});self.assertGreaterEqual(x["nominal_value_usd"],100)
    def test_two_actual_offers_not_core_based_on_exact_credit_scope(self):
        report=run(DATA,REG,dt(DATA["generated_at"]+"T12:00:00Z"));rows={x["provider"]:x for x in report["records"]}
        sail=rows["Sail Research"];base=rows["Baseten"]
        self.assertEqual(sail["screen"],"excluded")
        self.assertIn("upstream_model",sail["blocked"])
        self.assertEqual(sail["checks"]["upstream_model"]["source"],"https://www.sailresearch.com/startups")
        self.assertEqual(base["screen"],"excluded")
        self.assertIn("general_api_credit_100",base["blocked"])
        self.assertEqual(base["checks"]["general_api_credit_100"]["source"],"https://docs.baseten.co/grid/manage")
        self.assertEqual(base["checks"]["upstream_model"]["state"],"unverified")
        self.assertEqual(report["summary"]["public_terms_candidate"],0)
        self.assertEqual(report["summary"]["unverified"],0)
        self.assertEqual(report["summary"]["excluded"],9)
        # No deletion or claim-status change for public broad-category history.
        for provider in ("Sail Research","Baseten"):
            self.assertEqual(next(x for x in DATA["offers"] if x["provider"]==provider)["status"],"pending")
        later=run(DATA,REG,dt("2027-01-05T00:00:00Z"))
        self.assertEqual({r["provider"]:r["screen"] for r in later["records"]}["Sail Research"],"unverified")
    def test_reviewed_synthetic_positive_is_only_public_candidate(self):
        d,r=synthetic();x=one(d,r);self.assertEqual(x["screen"],"public_terms_candidate")
        self.assertEqual(x["blocked"],[]);self.assertEqual(x["unverified"],[])
        self.assertEqual(x["upstream_source"],r["reviews"][0]["upstream_source"])
        self.assertIn("No account",run(d,r)["scope"])
    def test_each_unknown_blocks(self):
        for k in DIMENSIONS:
            d,r=synthetic();row=r["reviews"][0];row["checks"][k]["state"]="unverified"
            if k=="upstream_model":row["vendor"]=row["upstream_source"]=None
            self.assertEqual(one(d,r)["screen"],"unverified",k)
    def test_each_excluded_overrides_unknown(self):
        for k in DIMENSIONS:
            d,r=synthetic();row=r["reviews"][0];row["checks"][k]["state"]="excluded"
            if k=="upstream_model":row["vendor"]=row["upstream_source"]=None
            self.assertEqual(one(d,r)["screen"],"excluded",k)
    def test_card_preference_does_not_fake_eligibility(self):
        d,r=synthetic()
        for card in ("unknown","not_required","required","conditional"):
            o=d["offers"][0];o["card_requirement"]=card;r["reviews"][0]["record_sha256"]=record_hash(o)
            self.assertEqual(one(d,r)["card_requirement"],card);self.assertEqual(one(d,r)["screen"],"public_terms_candidate")
    def test_maximum_price_subscription_and_usage_are_not_credit_floor(self):
        for basis in ("reviewed_maximum","price_equivalent","subscription_value","typical_lower_reference"):
            d,r=synthetic();o=d["offers"][0];o["value_basis"]=basis;r["reviews"][0]["record_sha256"]=record_hash(o)
            self.assertIn("general_api_credit_100",one(d,r)["unverified"]);self.assertEqual(one(d,r)["screen"],"unverified")
    def test_below_threshold(self):
        d,r=synthetic();o=d["offers"][0];o["value_usd"]=99;r["reviews"][0]["record_sha256"]=record_hash(o)
        self.assertEqual(one(d,r)["screen"],"unverified")
    def test_exact_record_drift_and_missing_record_review(self):
        d,r=synthetic();d["offers"][0]["notes"]+=" amended"
        self.assertEqual(one(d,r)["screen"],"unverified");self.assertIsNone(one(d,r)["reviewed_on"])
        d,r=synthetic();r["reviews"]=[]
        self.assertEqual(one(d,r)["unverified"],list(DIMENSIONS))
    def test_stale_and_future(self):
        d,r=synthetic();self.assertEqual(one(d,r,dt("2027-01-04T00:00:00Z"))["screen"],"public_terms_candidate")
        self.assertEqual(one(d,r,dt("2027-01-05T00:00:00Z"))["screen"],"unverified")
        r["reviews"][0]["reviewed_on"]="2026-12-29"
        with self.assertRaises(ValueError):one(d,r)
    def test_expired_and_private_are_never_ranked(self):
        d,r=synthetic();o=d["offers"][0];o.update(expires_at="2026-12-28",deadline_at="2026-12-28T07:00:00Z",deadline_source=o["evidence_url"]);r["reviews"][0]["record_sha256"]=record_hash(o)
        self.assertEqual(one(d,r)["screen"],"expired")
        d,r=synthetic();d["offers"][0]["source_access"]="private_record"
        with self.assertRaises(ValueError):one(d,r)
        self.assertEqual(run(d,{"schema_version":1,"reviews":[]})["records"],[])
    def test_voice_compute_product_internal_not_core(self):
        for cat in ("voice-api","search-api","compute","coding-agent","residential-ip"):
            d,r=synthetic();d["offers"][0]["category"]=cat
            self.assertEqual(run(d,{"schema_version":1,"reviews":[]})["outside_core_or_nonpublic"],1)
            with self.assertRaises(ValueError):one(d,r)
    def test_missing_duplicate_wrong_fields_rejected(self):
        d,r=synthetic();r["reviews"]*=2
        with self.assertRaises(ValueError):one(d,r)
        d,r=synthetic();del r["reviews"][0]["checks"]["mainland_api"]
        with self.assertRaises(ValueError):one(d,r)
        d,r=synthetic();r["reviews"][0]["email"]="not permitted"
        with self.assertRaises(ValueError):one(d,r)
    def test_missing_source_false_host_query_and_credentials_rejected(self):
        for bad in (None,"http://baseten.co/","https://baseten.co.other.invalid","https://baseten.co/?invite=redacted","https://example@baseten.co/"):
            d,r=synthetic();r["reviews"][0]["checks"]["mainland_api"]["source"]=bad
            with self.assertRaises(ValueError):one(d,r)
    def test_model_name_and_compatibility_are_not_upstream_auth(self):
        for v,u in ((None,None),("OpenAI","https://docs.baseten.co/reference/inference-api/overview"),("Other","https://openai.com/"),("Anthropic","https://openai.com/")):
            d,r=synthetic();r["reviews"][0]["vendor"]=v;r["reviews"][0]["upstream_source"]=u
            with self.assertRaises(ValueError):one(d,r)
    def test_core_review_reason_privacy_guard_no_sensitive_output(self):
        for value in ("Synthetic contact contact@example.invalid","Synthetic account balance was USD 987.65","Synthetic API key: synthetic_canary_123"):
            d,r=synthetic();r["reviews"][0]["checks"]["mainland_api"]["reason"]=value
            with self.assertRaises(ValueError) as cm:one(d,r)
            self.assertNotIn(value,str(cm.exception))
    def test_core_review_source_path_no_private_canary(self):
        d,r=synthetic();r["reviews"][0]["checks"]["mainland_api"]["source"]="https://www.baseten.co/contact@example.invalid"
        with self.assertRaises(ValueError):one(d,r)
        d,r=synthetic();r["reviews"][0]["upstream_source"]="https://developers.openai.com/contact@example.invalid"
        with self.assertRaises(ValueError):one(d,r)
    def test_core_review_allows_only_https_default_port_and_exact_provider_hosts(self):
        for url in ("https://www.baseten.co:8443/","https://www.baseten.co.other.invalid/","https://other.invalid/"):
            d,r=synthetic();r["reviews"][0]["checks"]["mainland_api"]["source"]=url
            with self.assertRaises(ValueError):one(d,r)
        d,r=synthetic();r["reviews"][0]["checks"]["mainland_api"]["source"]="https://www.baseten.co:443/"
        self.assertEqual(one(d,r)["screen"],"public_terms_candidate")
    def test_false_pin_and_invalid_registry_json(self):
        d,r=synthetic();r["reviews"][0]["record_sha256"]="0"*64
        self.assertEqual(one(d,r)["screen"],"unverified")
        with self.assertRaises(ValueError):screen(d,b'{"schema_version":1,"reviews":[],"reviews":[]}',AT)
if __name__=="__main__":unittest.main(verbosity=2)
