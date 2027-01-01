import copy,hashlib,json,pathlib,subprocess,sys,tempfile,unittest
from plan_public_reviews import plan
from report_offer_health import dt
from review_existing_offers import record_hash
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=(ROOT/'scripts/fixtures/offer-value-20261228.json').read_bytes()
DATA=json.loads(BASE)
def watch(items=()):
 return {"schema_version":1,"watch":list(items)}
def entry(provider="Keenable",date="2026-12-29",url="https://docs.keenable.ai/credits"):
 o=next(o for o in DATA["offers"] if o["provider"]==provider)
 return {"provider":provider,"name":o["name"],"next_review_on":date,"reason":"Public terms conflict review","additional_urls":[url]}
def b(x):return json.dumps(x).encode()
def run(when="2026-12-28T03:00:00Z",w=None,base=BASE,limit=50):
 return plan(base,b(w or watch()),dt(when),limit)
class TestQueue(unittest.TestCase):
 def test_actual_fixture_only_due_devin(self):
  q=run();self.assertEqual(q["due_count"],1);i=q["items"][0];self.assertEqual(i["provider"],"Devin");self.assertEqual(i["deadline_precision"],"date_only_utc_day_end")
  self.assertEqual(q["base_sha256"],hashlib.sha256(BASE).hexdigest());self.assertEqual(i["record_sha256"],record_hash(next(o for o in DATA["offers"] if o["provider"]=="Devin")))
 def test_future_source_watch_does_not_create_work(self):
  self.assertEqual(run(w=watch([entry()]))["due_count"],1)
 def test_due_watch_included_below_imminent(self):
  q=run("2026-12-29T01:00:00Z",watch([entry()]));self.assertEqual([x["priority"] for x in q["items"]],[1,2]);self.assertEqual(q["items"][1]["provider"],"Keenable");self.assertIn("source watch due",q["items"][1]["reasons"][0])
 def test_stale_at_eight_utc_days(self):
  self.assertEqual(run("2027-01-04T00:00:00Z")["due_count"],1) # 7 days, expired Devin only
  r=run("2027-01-05T00:00:00Z");self.assertEqual(r["due_count"],4);self.assertEqual(r["items"][0]["priority"],0);self.assertEqual(r["items"][0]["suggested_action"],"review_for_closure")
 def test_date_only_boundary_and_never_auto_close(self):
  a=run("2027-01-03T23:59:59Z")["items"][0];self.assertEqual(a["priority"],1)
  z=run("2027-01-04T00:00:00Z")["items"][0];self.assertEqual(z["priority"],0);self.assertTrue(z["not_claimed"])
 def test_exact_deadline_boundary(self):
  data=copy.deepcopy(DATA);o=next(x for x in data["offers"] if x["provider"]=="Devin");o.update(expires_at="2027-01-01",deadline_at="2027-01-01T07:59:00Z",deadline_source="https://docs.devin.ai/admin/billing/chatgpt")
  self.assertEqual(run("2027-01-01T07:58:59Z",base=b(data))["items"][0]["priority"],1)
  z=run("2027-01-01T07:59:00Z",base=b(data))["items"][0];self.assertEqual(z["priority"],0);self.assertEqual(z["deadline_precision"],"exact_utc")
 def test_dead_never_revived_even_watch(self):
  data=copy.deepcopy(DATA);o=next(x for x in data["offers"] if x["provider"]=="Keenable");o["status"]="dead"
  q=run("2026-12-29T01:00:00Z",watch([entry()]),base=b(data));self.assertNotIn("Keenable",[x["provider"] for x in q["items"]])
 def test_private_firsthand_watch_rejected(self):
  with self.assertRaisesRegex(ValueError,"private"):run(w=watch([entry("apikey.casa")]))
 def test_unknown_and_unverified_watch_rejected(self):
  for mutate in [lambda e:e.update(name="missing"),lambda e:e.update(additional_urls=["http://example.com"]),lambda e:e.update(additional_urls=["https://x:pw@example.com"]),lambda e:e.update(next_review_on="not-date"),lambda e:e.update(reason="")]:
   e=entry();mutate(e)
   with self.assertRaises(ValueError):run(w=watch([e]))
 def test_watch_privacy_guard_rejects_synthetic_data_before_output(self):
  cases=[
   {"reason":"Contact test@example.invalid"},
   {"reason":"API key: fixture_only_123456"},
   {"reason":"account balance is $123"},
   {"reason":"See https://example.invalid/help?token=fixture"},
   {"additional_urls":["https://example.invalid/help?token=fixture"]},
   {"additional_urls":["https://example.invalid/#invite=fixture"]},
   {"additional_urls":["https://example.invalid/?next=https%3A%2F%2Fexample.invalid%2F%3Femail%3Dtest%2540example.invalid"]},
   {"additional_urls":["https://example.invalid/path/test%40example.invalid"]},
  ]
  for fields in cases:
   with self.subTest(fields=list(fields)):
    e=entry();e.update(fields)
    with self.assertRaisesRegex(ValueError,"public watch privacy guard"):
     run("2026-12-29T01:00:00Z",watch([e]))
 def test_future_watch_privacy_guard_and_cli_does_not_echo(self):
  e=entry(date="2027-01-01");e["reason"]="Invite code: fixture_only_123456"
  with tempfile.TemporaryDirectory() as t:
   f=pathlib.Path(t)/"base.json";w=pathlib.Path(t)/"watch.json";f.write_bytes(BASE);w.write_bytes(b(watch([e])))
   cmd=[sys.executable,str(ROOT/"scripts/plan_public_reviews.py"),str(f),"--watch",str(w),"--at","2026-12-28T03:00:00Z"]
   r=subprocess.run(cmd,capture_output=True)
   self.assertEqual(r.returncode,1)
   self.assertNotIn(b"fixture_only",r.stdout+r.stderr)
   self.assertIn(b"public watch privacy guard",r.stderr)
 def test_duplicate_watch_rejected(self):
  with self.assertRaises(ValueError):run(w=watch([entry(),entry()]))
 def test_limit_and_no_private_output(self):
  r=run("2027-01-05T12:00:00Z",limit=1);self.assertEqual(r["returned_count"],1);self.assertEqual(r["omitted_by_limit"],3);self.assertNotIn("apikey.casa",json.dumps(r))
 def test_duplicate_json_rejected(self):
  with self.assertRaises(ValueError):plan(BASE,b'{"schema_version":1,"watch":[],"watch":[]}',dt("2026-12-28T03:00:00Z"))
 def test_watch_sources_deduped(self):
  r=run("2026-12-29T01:00:00Z",watch([entry(url="https://docs.keenable.ai/credits")]))
  i=next(i for i in r["items"] if i["provider"]=="Keenable");self.assertEqual(i["public_sources"],["https://docs.keenable.ai/credits"])
 def test_cli_readonly_and_error(self):
  with tempfile.TemporaryDirectory() as t:
   f=pathlib.Path(t)/"base.json";w=pathlib.Path(t)/"watch.json";f.write_bytes(BASE);w.write_bytes(b(watch()))
   # The actual CLI reads the current registry: use its latest reviewed date.
   holds=json.loads((ROOT/"scripts/public-candidate-holds.json").read_bytes())
   at=max("2026-12-28",*(x["reviewed_on"] for x in holds["holds"]))+"T03:00:00Z"
   cmd=[sys.executable,str(ROOT/"scripts/plan_public_reviews.py"),str(f),"--watch",str(w),"--at",at]
   r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)["due_count"],1)
   r=subprocess.run([*cmd,"--limit","0"],capture_output=True);self.assertEqual(r.returncode,1);self.assertNotIn(b"Traceback",r.stderr)
   self.assertEqual(f.read_bytes(),BASE);self.assertEqual(w.read_bytes(),b(watch()))
 def test_holds_separate_due_no_release_and_limit(self):
  hrdata=json.loads((ROOT/"scripts/public-candidate-holds.json").read_bytes());hrdata["holds"]=[h for h in hrdata["holds"] if h["id"] not in {"nebius-builder-mixed-value","research-software-catalyst-amount-unconfirmed","gcc-public-fund-form-closed","vonage-startups-form-paused"}];hr=b(hrdata)
  before=plan(BASE,b(watch()),dt("2027-01-01T23:59:59Z"),50,hr)
  self.assertEqual(before["hold_review"]["due_count"],0);self.assertEqual(before["hold_review"]["hold_count"],9)
  q=plan(BASE,b(watch()),dt("2027-01-02T00:00:00Z"),50,hr)
  self.assertEqual(q["hold_review"]["due_count"],1);self.assertEqual(q["hold_review"]["items"][0]["provider"],"Trelis")
  self.assertTrue(q["hold_review"]["items"][0]["hold_remains"])
  q=plan(BASE,b(watch()),dt("2027-01-05T00:00:00Z"),1,hr)
  self.assertEqual(q["hold_review"]["due_count"],7);self.assertEqual(q["hold_review"]["returned_count"],1);self.assertEqual(q["hold_review"]["omitted_by_limit"],6)
  self.assertNotIn("Trelis",[x["provider"] for x in q["items"]]);self.assertNotIn("candidate_sources",q["hold_review"]["items"][0])
  self.assertEqual(q["hold_review"]["registry_sha256"],hashlib.sha256(hr).hexdigest())
 def test_hanzo_recheck_is_not_automatic_release(self):
  hr=(ROOT/"scripts/public-candidate-holds.json").read_bytes()
  for day,want in (("2027-01-07T23:59:59Z",False),("2027-01-08T00:00:00Z",True)):
   q=plan(BASE,b(watch()),dt(day),50,hr)
   rows=[x for x in q["hold_review"]["items"] if x["provider"]=="Hanzo AI"]
   self.assertEqual(bool(rows),want)
   if rows:self.assertTrue(rows[0]["hold_remains"])
 def test_invalid_hold_registry_fails_closed(self):
  with self.assertRaises(ValueError):plan(BASE,b(watch()),dt("2026-12-28T03:00:00Z"),50,b({"schema_version":1,"holds":[{}]}))
 def test_cli_default_hold_registry_and_actual_watch_targets(self):
  hr=(ROOT/"scripts/public-candidate-holds.json").read_bytes()
  base=(ROOT/"offers.json").read_bytes();watchraw=(ROOT/"scripts/public-source-watch.json").read_bytes()
  q=plan(base,watchraw,dt(max("2026-12-31",json.loads(base)["generated_at"])+"T00:00:00Z"),50,hr)
  self.assertTrue(any(x["provider"]=="Baseten" and any("source watch due" in r for r in x["reasons"]) for x in q["items"]))
  self.assertTrue(any(x["provider"]=="Grok" and any("source watch due" in r for r in x["reasons"]) for x in q["items"]))
  self.assertTrue(any(x["id"]=="research-software-catalyst-amount-unconfirmed" and x["hold_remains"] for x in q["hold_review"]["items"]))
 def test_actual_closed_gcc_vonage_follow_up_dates(self):
  base=(ROOT/"offers.json").read_bytes();wr=(ROOT/"scripts/public-source-watch.json").read_bytes();hr=(ROOT/"scripts/public-candidate-holds.json").read_bytes()
  before=plan(base,wr,dt("2027-01-03T23:59:59Z"),50,hr)
  self.assertFalse(any(h["id"]=="gcc-public-fund-form-closed" for h in before["hold_review"]["items"]))
  on=plan(base,wr,dt("2027-01-04T00:00:00Z"),50,hr)
  self.assertTrue(any(h["id"]=="gcc-public-fund-form-closed" and h["hold_remains"] for h in on["hold_review"]["items"]))
  self.assertFalse(any(h["id"]=="vonage-startups-form-paused" for h in on["hold_review"]["items"]))
  on2=plan(base,wr,dt("2027-01-05T00:00:00Z"),50,hr)
  self.assertTrue(any(h["id"]=="vonage-startups-form-paused" and h["hold_remains"] for h in on2["hold_review"]["items"]))
if __name__=="__main__":unittest.main(verbosity=2)
