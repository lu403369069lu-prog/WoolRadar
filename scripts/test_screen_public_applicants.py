import copy, hashlib, json, pathlib, re, subprocess, sys, tempfile, unittest
from screen_public_applicants import screen
from render_offers import applicant_snapshot, update
from report_offer_health import dt
from review_existing_offers import record_hash
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=(ROOT/'scripts/fixtures/offer-value-20261228.json').read_bytes()
DATA=json.loads(BASE)
def b(x):return json.dumps(x).encode()
def row(provider='Keenable',route='ordinary_account'):
 o=next(x for x in DATA['offers'] if x['provider']==provider)
 return {'provider':provider,'name':o['name'],'record_sha256':record_hash(o),'applicant_route':route,'public_condition':'Reviewed public prerequisite.'}
def reg(rows=()):return {'schema_version':1,'routes':list(rows)}
def run(rows=(),data=DATA,at='2026-12-28T04:10:00Z'):return screen(b(data),b(reg(rows)),dt(at))
def lookup(r,provider='Keenable'):return next(x for x in r['records'] if x['provider']==provider)
class TestScreen(unittest.TestCase):
 def test_matching_review(self):
  r=run([row()]);o=lookup(r);self.assertEqual(o['applicant_route'],'ordinary_account');self.assertEqual(o['individual_eligibility'],'not_established');self.assertTrue(o['not_claimed']);self.assertEqual(r['catalogue_sha256'],hashlib.sha256(b(DATA)).hexdigest())
 def test_no_registry_stays_unknown(self):
  r=run();self.assertEqual(r['groups']['unreviewed_or_changed'],r['count']);self.assertNotIn('Reviewed public prerequisite.',json.dumps(r))
 def test_changed_terms_invalidates_pin(self):
  d=copy.deepcopy(DATA);next(x for x in d['offers'] if x['provider']=='Keenable')['notes']+=' Updated.'
  o=lookup(run([row()],d));self.assertEqual(o['applicant_route'],'unreviewed_or_changed');self.assertNotIn('Reviewed public prerequisite',o['public_condition'])
 def test_unknown_pin_ignored(self):
  e=row();e['record_sha256']='0'*64;self.assertEqual(lookup(run([e]))['applicant_route'],'unreviewed_or_changed')
 def test_dead_is_excluded(self):
  d=copy.deepcopy(DATA);next(x for x in d['offers'] if x['provider']=='Keenable')['status']='dead'
  self.assertNotIn('Keenable',[x['provider'] for x in run([row()],d)['records']])
 def test_stale_excluded(self):
  self.assertEqual(run([row()],at='2027-01-05T00:00:00Z')['count'],0)
 def test_exact_deadline(self):
  d=copy.deepcopy(DATA);o=next(x for x in d['offers'] if x['provider']=='Keenable')
  o.update(expires_at='2026-12-28',deadline_at='2026-12-28T04:15:00Z',deadline_source=o['evidence_url'])
  r=row();r['record_sha256']=record_hash(o)
  self.assertEqual(lookup(run([r],d,'2026-12-28T04:14:59Z'))['applicant_route'],'ordinary_account')
  self.assertNotIn('Keenable',[x['provider'] for x in run([r],d,'2026-12-28T04:15:00Z')['records']])
 def test_private_records_never_output(self):
  r=run();text=json.dumps(r);self.assertNotIn('apikey.casa',text);self.assertNotIn('NodeSeek',text)
  with self.assertRaisesRegex(ValueError,'private'):run([row('apikey.casa')])
 def test_duplicate_and_missing_route(self):
  with self.assertRaises(ValueError):run([row(),row()])
  x=row();x['provider']='missing'
  with self.assertRaises(ValueError):run([x])
 def test_reject_invalid_route_and_hash(self):
  for k,v in [('applicant_route','approved'),('record_sha256','abc'),('public_condition','')]:
   x=row();x[k]=v
   with self.assertRaises(ValueError):run([x])
 def test_duplicate_json_rejected(self):
  with self.assertRaises(ValueError):screen(BASE,b'{"schema_version":1,"routes":[],"routes":[]}',dt('2026-12-28T04:10:00Z'))
 def test_under_threshold_excluded(self):
  d=copy.deepcopy(DATA);o=next(x for x in d['offers'] if x['provider']=='Keenable');o['value_usd']=99
  self.assertNotIn('Keenable',[x['provider'] for x in run([row()],d)['records']])
 def test_ambassador_requires_distinct_route(self):
  r=run([row(route="ambassador_activity_required")]);o=lookup(r)
  self.assertEqual(o["applicant_route"],"ambassador_activity_required")
  self.assertEqual(r["groups"]["ordinary_account"],0)
  self.assertEqual(o["individual_eligibility"],"not_established")
 def test_data_sharing_prerequisite_separate(self):
  r=run([row(route="data_sharing_required")]);o=lookup(r)
  self.assertEqual(o["applicant_route"],"data_sharing_required")
  self.assertEqual(r["groups"]["ordinary_account"],0)
  self.assertEqual(o["individual_eligibility"],"not_established")
 def test_bootstrapped_no_ordinary_route(self):
  r=run([row(route="bootstrapped_product_review")]);o=lookup(r)
  self.assertEqual(o["applicant_route"],"bootstrapped_product_review")
  self.assertEqual(r["groups"]["ordinary_account"],0)
  self.assertEqual(r["groups"]["individual_project_explicit"],0)
  self.assertEqual(o["individual_eligibility"],"not_established")
 def test_explicit_personal_review_not_ordinary(self):
  r=run([row(route="personal_review_explicit")]);o=lookup(r)
  self.assertEqual(o["applicant_route"],"personal_review_explicit")
  self.assertEqual(r["groups"]["ordinary_account"],0)
  self.assertEqual(o["individual_eligibility"],"not_established")
 def test_no_route_from_card(self):
  r=run();self.assertTrue(all(x['applicant_route']=='unreviewed_or_changed' for x in r['records'] if x['card_requirement']=='not_required'))
 def test_cli_readonly_and_invalid_registry(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp)/'base';w=pathlib.Path(tmp)/'registry';p.write_bytes(BASE);w.write_bytes(b(reg([row()])))
   cmd=[sys.executable,str(ROOT/'scripts/screen_public_applicants.py'),str(p),'--registry',str(w),'--at','2026-12-28T04:10:00Z']
   q=subprocess.run(cmd,capture_output=True);self.assertEqual(q.returncode,0,q.stderr);self.assertEqual(lookup(json.loads(q.stdout))['applicant_route'],'ordinary_account')
   self.assertEqual(p.read_bytes(),BASE);self.assertEqual(w.read_bytes(),b(reg([row()])))
   w.write_text('{}');q=subprocess.run(cmd,capture_output=True);self.assertEqual(q.returncode,1);self.assertNotIn(b'Traceback',q.stderr)


class TestEmbeddedApplicant(unittest.TestCase):
 def test_exact_pin_in_embedded_snapshot(self):
  out=applicant_snapshot(BASE,b(reg([row()])),DATA)
  self.assertEqual(out,{"schema_version":1,"routes":[row()]})
 def test_changed_record_does_not_render_known_route(self):
  d=copy.deepcopy(DATA);next(x for x in d["offers"] if x["provider"]=="Keenable")["notes"]+=" changed"
  self.assertEqual(applicant_snapshot(b(d),b(reg([row()])),d)["routes"],[])
 def test_empty_registry_valid_for_old_catalogue(self):
  self.assertEqual(applicant_snapshot(BASE,b(reg()),DATA),{"schema_version":1,"routes":[]})
 def test_private_registry_rejected(self):
  with self.assertRaises(ValueError):applicant_snapshot(BASE,b(reg([row("apikey.casa")])),DATA)
 def test_embedded_script_escaping_preserves_condition(self):
  r=row();r["public_condition"]="</script><script>alert('x')</script>&"
  payload=applicant_snapshot(BASE,b(reg([r])),DATA)
  html=(ROOT/"index.html").read_text()
  result=update(html,DATA,payload)
  raw=re.search(r'<script type="application/json" id="applicant-snapshot">(.*?)</script>',result,re.S).group(1)
  self.assertEqual(json.loads(raw),payload)
  self.assertNotIn("</script><script>",raw)
if __name__=='__main__':unittest.main(verbosity=2)
