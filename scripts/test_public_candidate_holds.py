import copy,hashlib,json,pathlib,unittest
from datetime import date,timedelta
from public_candidate_holds import DEFAULT,validated,matches,reject_pending,report
from intake_offers import review
ROOT=pathlib.Path(__file__).resolve().parents[1]
RAW=DEFAULT.read_bytes();REG=json.loads(RAW);DAY=max(date.fromisoformat(h["reviewed_on"]) for h in REG["holds"])
BASE=(ROOT/"scripts/fixtures/offer-status-20261228.json").read_bytes()
def offer(provider="Cline",url="https://cline.bot/oss-grant",status="pending"):
 return dict(provider=provider,name="Synthetic legacy grant candidate",amount="$1000",status=status,expires_at=None,evidence="Old official announcement",evidence_url=url,notes="Synthetic negative test",source_type="official_terms",source_access="public_source",evidence_date=str(DAY),category="coding-agent",deadline_at=None,deadline_source=None)
def enc(x):return json.dumps(x).encode()
class HoldTests(unittest.TestCase):
 def setUp(self):self.holds=validated(RAW,DAY)
 def test_thirteen_actual_public_holds(self):self.assertEqual(len(self.holds),13)
 def test_gcc_landing_and_linked_closed_routes_exact(self):
  for u in ["https://www.gccofficial.org/application/public","https://gccofficial.org/application/public","https://tally.so/r/44MzEb?utm_source=share","https://tally.so/r/nPKbb5"]:
   with self.assertRaisesRegex(ValueError,"gcc-public-fund-form-closed"):reject_pending(offer("GCC",u),self.holds)
  reject_pending(offer("GCC","https://www.gccofficial.org/application/special"),self.holds)
 def test_gcc_arbitrary_form_not_accepted_as_current_evidence(self):
  d=copy.deepcopy(REG);next(h for h in d["holds"] if h["id"]=="gcc-public-fund-form-closed")["current_evidence_url"]="https://tally.so/r/unrelated"
  with self.assertRaisesRegex(ValueError,"exact current evidence"):validated(enc(d),DAY)
 def test_vonage_announcement_and_intake_held_after_reopen_date(self):
  hs=validated(RAW,date(2027,1,5))
  for u in ["https://developer.vonage.com/en/startups","https://developer.vonage.com/en/blog/introducing-the-vonage-startup-program"]:
   with self.assertRaisesRegex(ValueError,"vonage-startups-form-paused"):reject_pending(offer("Vonage",u),hs)
  reject_pending(offer("Vonage","https://developer.vonage.com/en/distinct-campaign"),hs)
  r=report({"offers":[]},RAW,date(2027,1,5));h=next(x for x in r["holds"] if x["id"]=="vonage-startups-form-paused");self.assertTrue(h["review_due"] and h["hold_remains"])
 def test_nebius_mixed_bundle_source_not_new_eligibility(self):
  for u in ["https://nebius.com/blog/posts/introducing-the-nebius-ai-builder-program","https://nebius.com/builders-terms-and-conditions"]:
   with self.assertRaisesRegex(ValueError,"nebius-builder-mixed-value"):reject_pending(offer("Nebius",u),self.holds)
  for state in ["dead","verified"]:reject_pending(offer("Nebius","https://nebius.com/builders-terms-and-conditions",state),self.holds)
 def test_catalyst_source_only_pending_rules_not_cancellation(self):
  with self.assertRaisesRegex(ValueError,"research-software-catalyst-amount-unconfirmed"):reject_pending(offer("Research Software Catalyst Fund","https://researchsoftwarecatalyst.fund/apply"),self.holds)
  reject_pending(offer("Research Software Catalyst Fund","https://researchsoftwarecatalyst.fund/new-round"),self.holds)
  r=report({"offers":[]},RAW,max(DAY,date(2026,12,29)));h=next(x for x in r["holds"] if x["id"]=="research-software-catalyst-amount-unconfirmed");self.assertTrue(h["hold_remains"] and h["review_due"])
 def test_atlascloud_source_only_not_permanent_provider_ban(self):
  for url in ["https://atlascloud.ai/oss-program","https://www.atlascloud.ai/docs/oss-program"]:
   with self.assertRaisesRegex(ValueError,"atlascloud-oss-current-route"):reject_pending(offer("Atlas Cloud",url),self.holds)
  reject_pending(offer("Atlas Cloud","https://www.atlascloud.ai/new-campaign"),self.holds)
 def test_atlascloud_obsolete_localized_routes_hold_without_provider_ban(self):
  hs=validated(RAW,DAY)
  for path in ("/docs/en/oss-program","/docs/de/oss-program","/de/oss-program","/docs/fr/oss-program"):
   url="https://www.atlascloud.ai"+path
   with self.subTest(url=url):
    with self.assertRaisesRegex(ValueError,"atlascloud-oss-current-route"):reject_pending(offer("Atlas Cloud",url),hs)
    for status in ("dead","verified"):reject_pending(offer("Atlas Cloud",url,status),hs)
  reject_pending(offer("Atlas Cloud","https://www.atlascloud.ai/new-campaign"),hs)
 def test_anyscale_conflicting_offer_and_blog_not_ranked(self):
  for url in ["https://www.anyscale.com/pricing","https://www.anyscale.com/blog/announcing-anyscale-connect-for-kuberay?utm_source=old"]:
   with self.assertRaisesRegex(ValueError,"anyscale-trial-route-conflict"):reject_pending(offer("Anyscale",url),self.holds)
  reject_pending(offer("Anyscale","https://www.anyscale.com/new-campaign"),self.holds)
 def test_minirouter_paused_exact_source(self):
  with self.assertRaisesRegex(ValueError,"minirouter-startup-paused"):reject_pending(offer("MiniRouter","https://minirouter.sh/startups?utm_source=old"),self.holds)
  reject_pending(offer("MiniRouter","https://minirouter.sh/different-campaign"),self.holds)
 def test_asari_both_form_urls_and_homepage_held(self):
  for url in next(h for h in REG["holds"] if h["id"]=="asari-initial-credits-claimed")["candidate_sources"]:
   with self.assertRaisesRegex(ValueError,"asari-initial-credits-claimed"):reject_pending(offer("New title",url),self.holds)
 def test_asari_arbitrary_google_form_not_evidence(self):
  d=copy.deepcopy(REG);next(h for h in d["holds"] if h["id"]=="asari-initial-credits-claimed")["current_evidence_url"]="https://docs.google.com/forms/d/e/unrelated/viewform"
  with self.assertRaisesRegex(ValueError,"exact current evidence"):validated(enc(d),DAY)
 def test_cline_existing_form_even_if_renamed(self):
  o=offer("Unrelated title","https://docs.google.com/forms/d/e/1FAIpQLSfiwFaFEsXgz3UVrPbVLV_zzohDG-GpfojqSUGb_CdQGAC2hg/viewform?utm_source=old")
  self.assertEqual(matches(o,self.holds)[0]["id"],"cline-hosted-credit-winddown")
  with self.assertRaises(ValueError):reject_pending(o,self.holds)
 def test_provider_scope_alias_alternate_source(self):
  with self.assertRaises(ValueError):reject_pending(offer(" CLINEPASS ","https://cline.bot/new-credits"),self.holds)
 def test_only_exact_source_scope_preserves_distinct_new_campaign(self):
  reject_pending(offer("Akash","https://akash.network/new-future-initiative"),self.holds)
  with self.assertRaises(ValueError):reject_pending(offer("Akash","https://akash.network/roadmap/aep-72?utm_source=old"),self.holds)
 def test_trailing_slash_and_anchor(self):
  with self.assertRaises(ValueError):reject_pending(offer("Trelis","https://trelis.com/trelis-ai-grants#apply"),self.holds)
 def test_future_recheck_never_lifts_hold(self):
  hs=validated(RAW,date(2027,2,1));r=report({"offers":[]},RAW,date(2027,2,1));self.assertTrue(all(x["review_due"] and x["hold_remains"] for x in r["holds"]))
  with self.assertRaises(ValueError):reject_pending(offer(),hs)
 def test_dead_and_historical_preserved(self):
  for status in ["dead","verified"]:reject_pending(offer(status=status),self.holds)
 def test_hanzo_exact_unquantified_grant_not_ranked_or_future_provider_ban(self):
  u="https://hanzo.ai/grants"
  for url in (u,u+"/",u+"?utm_source=old"):
   with self.assertRaisesRegex(ValueError,"hanzo-grant-external-model-credit-unconfirmed"):reject_pending(offer("Hanzo AI",url),self.holds)
  reject_pending(offer("Hanzo AI","https://hanzo.ai/unrelated-example"),self.holds)
  for status in ("dead","verified"):reject_pending(offer("Hanzo AI",u,status),self.holds)
  d=copy.deepcopy(REG);d["holds"][-1]["current_evidence_url"]="https://docs.hanzo.ai/unrelated-example"
  with self.assertRaises(ValueError):validated(enc(d),DAY)
 def test_other_provider_not_blocked(self):
  reject_pending(offer("Replit","https://replit.com/holiday-promo-2026"),self.holds)
 def test_duplicate_source_or_id_rejected(self):
  for variant in ("id","source"):
   d=copy.deepcopy(REG);row=copy.deepcopy(d["holds"][0])
   if variant=="id":d["holds"].append(row)
   else:d["holds"][1]["candidate_sources"].append(row["candidate_sources"][0])
   with self.assertRaises(ValueError):validated(enc(d),DAY)
 def test_invalid_current_evidence_url(self):
  d=copy.deepcopy(REG);d["holds"][0]["current_evidence_url"]="https://docs.cline.bot@bad.example/joining-replit"
  with self.assertRaises(ValueError):validated(enc(d),DAY)
 def test_future_review_rejected(self):
  d=copy.deepcopy(REG);d["holds"][0]["reviewed_on"]=str(DAY+timedelta(days=1))
  with self.assertRaises(ValueError):validated(enc(d),DAY)
 def test_actual_registry_rejects_as_of_before_latest_review(self):
  with self.assertRaisesRegex(ValueError,"invalid hold dates"):validated(RAW,DAY-timedelta(days=1))
 def test_bad_state_and_empty_alias_rejected(self):
  for k,v in [("state","confirmed_active"),("provider_aliases",[]),("release_condition","")]:
   d=copy.deepcopy(REG);d["holds"][0][k]=v
   with self.assertRaises(ValueError):validated(enc(d),DAY)
 def test_no_conflicts_in_real_catalogue(self):
  data=json.loads((ROOT/"offers.json").read_bytes())
  r=report(data,RAW,DAY);self.assertEqual(r["catalogue_conflict_count"],0);self.assertEqual(r["mode"],"PUBLIC_SOURCE_REVIEW_HOLDS_NOT_ELIGIBILITY")
 def test_conflicting_pending_catalogue_rejected(self):
  with self.assertRaisesRegex(ValueError,"held"):report({"offers":[offer()]},RAW,DAY)
 def test_intake_fails_for_stale_but_official_announcement(self):
  pkt={"base_sha256":hashlib.sha256(BASE).hexdigest(),"reviewed_on":str(DAY),"candidates":[{"offer":offer(),"value_usd":1000,"value_basis":"reviewed_credit","review_note":"Old form accessible but not approved."}]}
  with self.assertRaisesRegex(ValueError,"held"):review(BASE,enc(pkt),DAY,["cline.bot"])
 def test_intake_accepts_unrelated_positive(self):
  pkt={"base_sha256":hashlib.sha256(BASE).hexdigest(),"reviewed_on":str(DAY),"candidates":[{"offer":offer("New example","https://example.org/legitimate"),"value_usd":1000,"value_basis":"reviewed_credit","review_note":"Synthetic review."}]}
  b,_=review(BASE,enc(pkt),DAY,["example.org"]);self.assertTrue(json.loads(b)["offers"][-1]["provider"]=="New example")
 def test_rendered_holds_separate_from_candidate_cards(self):
  from render_offers import render_holds
  from html.parser import HTMLParser
  class Scan(HTMLParser):
   def __init__(self):super().__init__();self.ids=[];self.links=[];self.classes=[]
   def handle_starttag(self,tag,attrs):
    a=dict(attrs);self.ids.append(a.get("id"));self.classes.append(a.get("class"))
    if tag=="a":self.links.append(a["href"])
  data=json.loads((ROOT/"offers.json").read_bytes())
  panel=render_holds(RAW,DAY,data);sc=Scan();sc.feed(panel)
  self.assertIn("source-holds",sc.ids);self.assertNotIn("offers",sc.ids)
  self.assertNotIn("offer",sc.classes);self.assertEqual(sc.classes.count("hold-entry"),len(REG["holds"]))
  self.assertEqual(sc.links,[h["current_evidence_url"] for h in REG["holds"]])
  self.assertNotIn("https://cline.bot/oss-grant",panel);self.assertIn("not reopening",panel)
 def test_render_holds_requires_valid_registry_and_no_conflict(self):
  from render_offers import render_holds
  with self.assertRaisesRegex(ValueError,"held"):render_holds(RAW,DAY,{"offers":[offer()]})
  d=copy.deepcopy(REG);d["holds"][0]["current_evidence_url"]="javascript:alert(1)"
  with self.assertRaises(ValueError):render_holds(enc(d),DAY,{"offers":[]})
 def test_render_escapes_text_and_does_not_release_past_due(self):
  from render_offers import render_holds
  d=copy.deepcopy(REG);d["holds"][0]["reason"]='<script>alert("test")</script>'
  panel=render_holds(enc(d),date(2027,2,1),{"offers":[]})
  self.assertNotIn("<script>",panel);self.assertIn("&lt;script&gt;",panel)
  self.assertIn("never releases a hold",panel);self.assertEqual(panel.count('class="hold-entry"'),len(REG["holds"]))
if __name__=="__main__":unittest.main(verbosity=2)
