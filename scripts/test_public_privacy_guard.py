"""Synthetic private-field canaries only; no real credentials or balances."""
import copy,json,pathlib,unittest
from datetime import date
from validate_offers import validate
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"offers.json").read_text())
TODAY=date.fromisoformat(DATA["generated_at"])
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
if __name__=="__main__":unittest.main(verbosity=2)
