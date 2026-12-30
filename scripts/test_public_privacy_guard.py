"""Synthetic private-field canaries only; no real credentials or balances."""
import copy,json,pathlib,unittest
from datetime import date
from validate_offers import validate
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"offers.json").read_text())
TODAY=date.fromisoformat(DATA["generated_at"])
HOLD_DAY=max(date.fromisoformat(h["reviewed_on"]) for h in json.loads((ROOT/"scripts/public-candidate-holds.json").read_bytes())["holds"])
class Privacy(unittest.TestCase):
    def check(self,field,value,want):
        d=copy.deepcopy(DATA);d["offers"][0][field]=value
        errors,_=validate(d,TODAY,report_expired=True)
        if want:
            self.assertTrue(any("public privacy guard" in e for e in errors))
            self.assertTrue(all(value not in e for e in errors),"guard must not echo canary")
        else:self.assertFalse(any("public privacy guard" in e for e in errors))
    def test_synthetic_contact_and_name(self):
        self.check("name","synthetic.person@example.invalid",True)
        self.check("notes","Synthetic source contact test: synthetic.person@example.invalid",True)
    def test_synthetic_credential_labels(self):
        for x in ("API key: synthetic_key_123","邀请码：synthetic_code_123","Invite code: synthetic_invite_123","redemption code=synthetic_code_123"):
            self.check("notes",x,True)
    def test_synthetic_balance(self):
        for x in ("The account balance still showed USD 987.65","账号余额：987.65"):
            self.check("evidence",x,True)
    def test_synthetic_private_url_parameters(self):
        for x in ("https://example.invalid/?api_key=synthetic_canary","https://example.invalid/?INVITE%5Fcode=synthetic","https://example.invalid/#token=synthetic","https://synthetic:dummy@example.invalid/"):
            self.check("evidence_url",x,True)
    def test_encoded_and_nested_url_data(self):
        bad=(
            "https://example.invalid/#%74oken=synthetic_canary",
            "https://example.invalid/?contact=synthetic.person%40example.invalid",
            "https://example.invalid/?next=https%3A%2F%2Fother.invalid%2F%3Ftoken%3Dsynthetic_canary",
            "https://example.invalid/#account_id=synthetic_canary",
            "https://example.invalid/#%2574oken%253Dsynthetic_canary",
            "https://example.invalid/?x=%FF",
        )
        for url in bad:
            with self.subTest(kind="synthetic encoded URL"):
                self.check("evidence_url",url,True)
        for url in ("https://example.invalid/docs#api-reference","https://example.invalid/docs?lang=en","https://example.invalid/docs/%E4%B8%AD%E6%96%87"):
            self.check("evidence_url",url,False)
    def test_nominal_value_and_generic_terms_allowed(self):
        for x in ("Official advertised USD 100 credit, no confirmed award.","Positive balance required; no credit card in published terms.","API key needed to call eligible models; no key or account test."):
            self.check("notes",x,False)
        self.check("evidence_url","https://example.invalid/docs?lang=en",False)
    def test_actual_catalogue_and_fixtures_no_observed_balance(self):
        for f in ("offers.json","scripts/fixtures/offer-status-20261228.json","scripts/fixtures/offer-value-20261228.json","scripts/fixtures/offer-health-20261228.json"):
            raw=json.loads((ROOT/f).read_text())
            d=raw.get("data",raw)
            if "offers" not in d:continue
            errors,_=validate(d,date.fromisoformat(d["generated_at"]),report_expired=True)
            self.assertFalse(any("privacy guard" in e for e in errors),f)

class AuxiliaryPrivacy(unittest.TestCase):
    """Synthetic canaries; check output entry points, including stale rows."""
    CANARY="fake.person@example.invalid"
    URL_CANARY="https://example.invalid/docs?%74oken=synthetic_canary"
    def rejected(self,run,canary):
        with self.assertRaisesRegex(ValueError,"public auxiliary privacy guard") as err:
            run()
        self.assertNotIn(canary,str(err.exception))
    def reg(self,name):
        return json.loads((ROOT/"scripts"/name).read_text())
    def enc(self,obj):
        return json.dumps(obj).encode()
    def test_public_registry_display_paths(self):
        from public_candidate_holds import validated
        from screen_public_applicants import screen
        from public_protocols import snapshot as protocol
        from public_region_reviews import snapshot as region
        from public_value_periods import snapshot as period
        from public_core_review import screen as core
        from render_offers import render_holds, applicant_snapshot
        from report_offer_health import dt
        base=(ROOT/"offers.json").read_bytes()
        at=dt(DATA["generated_at"]+"T00:00:00Z")
        routes=[
          ("public-candidate-holds.json","holds","reason",lambda x:render_holds(x,HOLD_DAY,DATA)),
          ("public-candidate-holds.json","holds","release_condition",lambda x:validated(x,HOLD_DAY)),
          ("public-applicant-routes.json","routes","public_condition",lambda x:applicant_snapshot(base,x,DATA)),
          ("public-protocols.json","protocols","scope",lambda x:protocol(DATA,x)),
          ("public-region-reviews.json","reviews","scope",lambda x:region(DATA,x)),
          ("public-value-periods.json","periods","review_note",lambda x:period(DATA,x)),
        ]
        for name,key,field,run in routes:
            for v in (self.CANARY,"Account balance showed USD 987.65","API key: synthetic_key_123","Reference "+self.URL_CANARY):
                with self.subTest(registry=name,field=field):
                    r=self.reg(name);r[key][0][field]=v
                    self.rejected(lambda:run(self.enc(r)),v)
        r=self.reg("public-core-reviews.json")
        check=next(iter(r["reviews"][0]["checks"].values()))
        check["reason"]="Reference "+self.URL_CANARY
        self.rejected(lambda:core(DATA,self.enc(r),at),self.URL_CANARY)
    def test_hold_lists_and_exact_host_urls(self):
        from public_candidate_holds import validated
        r=self.reg("public-candidate-holds.json");row=r["holds"][0]
        row["provider_aliases"].append(self.CANARY)
        self.rejected(lambda:validated(self.enc(r),HOLD_DAY),self.CANARY)
        r=self.reg("public-candidate-holds.json")
        r["holds"][0]["candidate_sources"].append(self.URL_CANARY)
        self.rejected(lambda:validated(self.enc(r),HOLD_DAY),self.URL_CANARY)
        r=self.reg("public-candidate-holds.json")
        r["holds"][0]["current_evidence_url"]+="?token=synthetic_canary"
        self.rejected(lambda:validated(self.enc(r),HOLD_DAY),"synthetic_canary")
    def test_protocol_source_pin_does_not_grant_private_query(self):
        from public_protocols import snapshot
        r=self.reg("public-protocols.json")
        r["protocols"][0]["source_url"]+="?token=synthetic_canary"
        self.rejected(lambda:snapshot(DATA,self.enc(r)),"synthetic_canary")
    def test_stale_pin_does_not_bypass_privacy(self):
        from screen_public_applicants import screen
        from report_offer_health import dt
        r=self.reg("public-applicant-routes.json")
        r["routes"][0]["record_sha256"]="0"*64
        r["routes"][0]["public_condition"]=self.CANARY
        self.rejected(lambda:screen((ROOT/"offers.json").read_bytes(),self.enc(r),dt(DATA["generated_at"]+"T00:00:00Z")),self.CANARY)
    def test_public_staging_receipt_notes(self):
        from test_stage_applicant_reviews import review,run
        from test_review_existing_offers import refresh,run as run_refresh
        from test_public_candidate_holds import BASE as holdbase,offer,DAY as hold_day
        from intake_offers import review as intake
        import hashlib
        for field in ("public_condition","review_note"):
            r=review();r[field]=self.CANARY
            self.rejected(lambda:run([r]),self.CANARY)
        c=refresh();c["reason"]=self.CANARY
        self.rejected(lambda:run_refresh([c]),self.CANARY)
        packet={"base_sha256":hashlib.sha256(holdbase).hexdigest(),"reviewed_on":str(hold_day),"candidates":[{"offer":offer("New example","https://example.org/legitimate"),"value_usd":1000,"value_basis":"reviewed_credit","review_note":self.CANARY}]}
        self.rejected(lambda:intake(holdbase,self.enc(packet),hold_day,["example.org"]),self.CANARY)
    def test_public_positive_text_and_source(self):
        from validate_offers import guard_public_auxiliary
        guard_public_auxiliary({"scope":"API key required; published credit USD 100; no account test. https://example.invalid/docs?lang=en","source_url":"https://example.invalid/docs#api-reference","provider_aliases":["Example"]})

if __name__=="__main__":unittest.main(verbosity=2)
