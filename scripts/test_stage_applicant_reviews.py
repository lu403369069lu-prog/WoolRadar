import copy, hashlib, json, pathlib, subprocess, sys, tempfile, unittest
from stage_applicant_reviews import stage
from screen_public_applicants import screen
from review_existing_offers import record_hash
from report_offer_health import dt
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=(ROOT/'scripts/fixtures/offer-value-20261228.json').read_bytes()
DATA=json.loads(BASE)
AT='2026-12-28T04:37:00Z'
def b(x):return json.dumps(x).encode()
def hash_(x):return hashlib.sha256(x).hexdigest()
def offer(provider='Keenable',data=DATA):return next(x for x in data['offers'] if x['provider']==provider)
def route(provider='Keenable',data=DATA):
 o=offer(provider,data);return dict(provider=o['provider'],name=o['name'],record_sha256=record_hash(o),applicant_route='ordinary_account',public_condition='Reviewed public condition.')
def registry(rows=()):return b({'schema_version':1,'routes':list(rows)})
def review(provider='Keenable',data=DATA,prior=None,kind='ordinary_account'):
 o=offer(provider,data);return dict(provider=o['provider'],name=o['name'],record_sha256=record_hash(o),previous_route_sha256=record_hash(prior) if prior else None,applicant_route=kind,public_condition='New explicit public review.',source_url=o['evidence_url'],review_note='Public terms read by operator; not an account or API check.')
def packet(rows,base=BASE,reg=registry(),at=AT):
 return dict(catalogue_sha256=hash_(base),registry_sha256=hash_(reg),reviewed_at=at,reviews=rows)
def run(rows,base=BASE,reg=registry(),at=AT):
 return stage(base,reg,b(packet(rows,base,reg)),dt(at))
class Tests(unittest.TestCase):
 def test_new_explicit_review_only_registry_changes(self):
  payload,receipt=run([review()]);d=json.loads(payload)
  self.assertEqual(len(d['routes']),1);self.assertEqual(d['routes'][0]['record_sha256'],record_hash(offer()))
  self.assertEqual(receipt['catalogue_sha256'],hash_(BASE));self.assertEqual(receipt['mode'],'STAGED_PUBLIC_ROUTE_REVIEW_NOT_ELIGIBILITY')
  self.assertEqual(screen(BASE,payload,dt(AT))['groups']['ordinary_account'],1)
 def test_refresh_exact_changed_record_and_preserve_other(self):
  prior=route();other=route('Devin');r=registry([prior,other]);data=copy.deepcopy(DATA);offer(data=data)['notes']+=' Public terms changed.'
  raw=b(data);payload,receipt=run([review(data=data,prior=prior,kind='application_eligibility_unclear')],raw,r)
  new=json.loads(payload)['routes'];self.assertEqual(new[1],other);self.assertEqual(new[0]['record_sha256'],record_hash(offer(data=data)))
  self.assertEqual(new[0]['applicant_route'],'application_eligibility_unclear')
  self.assertEqual(receipt['events'][0]['previous_route_sha256'],record_hash(prior))
 def test_stale_base_or_registry_rejected(self):
  for k in ['catalogue_sha256','registry_sha256']:
   p=packet([review()]);p[k]='0'*64
   with self.assertRaisesRegex(ValueError,'changed'):stage(BASE,registry(),b(p),dt(AT))
 def test_specialized_project_route_stages_without_personal_eligibility(self):
  x=review(kind="specialized_project_required")
  payload,receipt=run([x])
  r=screen(BASE,payload,dt(AT))
  self.assertEqual(r["groups"]["specialized_project_required"],1)
  self.assertEqual(r["groups"]["ordinary_account"],0)
 def test_unsupported_route_rejected(self):
  with self.assertRaises(ValueError):run([review(kind='approved')])
 def test_wrong_source_and_record_pin(self):
  for k,v in [('source_url','https://example.com'),('record_sha256','0'*64)]:
   x=review();x[k]=v
   with self.assertRaisesRegex(ValueError,'record or source'):run([x])
 def test_wrong_previous_pin_rejected(self):
  prior=route();r=registry([prior])
  with self.assertRaisesRegex(ValueError,'previous route'):run([review()],reg=r)
 def test_duplicate_review_rejected(self):
  with self.assertRaisesRegex(ValueError,'duplicate'):run([review(),review()])
 def test_private_and_subthreshold_rejected(self):
  with self.assertRaisesRegex(ValueError,'not current public'):run([review('apikey.casa')])
  d=copy.deepcopy(DATA);offer(data=d)['value_usd']=99
  with self.assertRaisesRegex(ValueError,'not current public'):run([review(data=d)],b(d))
 def test_expired_and_stale_rejected(self):
  d=copy.deepcopy(DATA);o=offer(data=d);o.update(expires_at='2026-12-28',deadline_at='2026-12-28T04:00:00Z',deadline_source=o['evidence_url'])
  with self.assertRaisesRegex(ValueError,'not current public'):run([review(data=d)],b(d))
  with self.assertRaisesRegex(ValueError,'not current public'):stage(BASE,registry(),b(packet([review()],at='2027-01-05T04:37:00Z')),dt('2027-01-05T04:37:00Z'))
 def test_noop_rejected(self):
  old=route();x=review(prior=old);x['public_condition']=old['public_condition']
  with self.assertRaisesRegex(ValueError,'no meaningful'):run([x],reg=registry([old]))
 def test_future_or_predating_review_rejected(self):
  for at in ['2026-12-29T04:37:00Z','2026-12-20T04:37:00Z','2026-12-27T04:37:00Z']:
   p=packet([review()],at=at)
   with self.assertRaisesRegex(ValueError,'review'):stage(BASE,registry(),b(p),dt(AT))
 def test_canonical_identity_rejected(self):
  r=review();r['provider']='KEENABLE'
  with self.assertRaisesRegex(ValueError,'canonical'):run([r])
 def test_cli_distinct_nonoverwrite(self):
  with tempfile.TemporaryDirectory() as t:
   base,reg,p,out,receipt=[pathlib.Path(t)/x for x in ('base','registry','packet','out','receipt')]
   base.write_bytes(BASE);reg.write_bytes(registry());p.write_bytes(b(packet([review()])))
   cmd=[sys.executable,str(ROOT/'scripts/stage_applicant_reviews.py'),'--catalogue',str(base),'--registry',str(reg),'--packet',str(p),'--output',str(out),'--receipt',str(receipt),'--at',AT]
   r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,0,r.stderr);self.assertTrue(out.exists())
   self.assertEqual(base.read_bytes(),BASE);self.assertEqual(reg.read_bytes(),registry())
   r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,1);self.assertNotIn(b'Traceback',r.stderr)
if __name__=='__main__':unittest.main(verbosity=2)
