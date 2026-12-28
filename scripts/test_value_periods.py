import copy,json,pathlib,unittest
from public_value_periods import snapshot
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/'offers.json').read_bytes())
REG=json.loads((ROOT/'scripts/public-value-periods.json').read_bytes())
def enc(d):return json.dumps(d).encode()
def row(provider,name=None):
 return next(r for r in REG['periods'] if r['provider']==provider and (name is None or r['name']==name))
class PeriodTests(unittest.TestCase):
 def test_actual_scope(self):
  out=snapshot(DATA,enc(REG));self.assertTrue(any(r['provider']=='Grok' for r in out['periods']))
  self.assertEqual(row('Grok')['period'],'monthly_price_reference')
  self.assertEqual(row('Kilo','Open-source sponsorship credits (higher tiers)')['period'],'monthly_allowance')
  self.assertEqual(row('OpenAI','API daily tokens for eligible shared traffic')['period'],'monthly_scenario')
  self.assertEqual(row('Replit')['period'],'fixed_subscription')
  self.assertEqual(row('Firecrawl')['period'],'award_total')
 def test_changed_record_fails_closed(self):
  d=copy.deepcopy(DATA);next(o for o in d['offers'] if o['provider']=='Grok')['notes']+=' changed'
  self.assertFalse(any(r['provider']=='Grok' for r in snapshot(d,enc(REG))['periods']))
 def test_private_dead_and_subthreshold_fail_closed(self):
  for k,v in [('source_access','private_record'),('status','dead'),('value_usd',99)]:
   d=copy.deepcopy(DATA);next(o for o in d['offers'] if o['provider']=='Grok')[k]=v
   self.assertFalse(any(r['provider']=='Grok' for r in snapshot(d,enc(REG))['periods']))
 def test_unknown_period_invalid(self):
  d=copy.deepcopy(REG);d['periods'][0]['period']='annual_guarantee'
  with self.assertRaises(ValueError):snapshot(DATA,enc(d))
 def test_duplicate_invalid(self):
  d=copy.deepcopy(REG);d['periods'].append(d['periods'][0])
  with self.assertRaises(ValueError):snapshot(DATA,enc(d))
 def test_bad_pin(self):
  d=copy.deepcopy(REG);d['periods'][0]['record_sha256']='0'*64
  self.assertFalse(any(r['provider']==d['periods'][0]['provider'] and r['name']==d['periods'][0]['name'] for r in snapshot(DATA,enc(d))['periods']))
 def test_unreviewed_offer_not_classified(self):
  d=copy.deepcopy(REG);d['periods']=[r for r in d['periods'] if r['provider']!='Grok']
  self.assertFalse(any(r['provider']=='Grok' for r in snapshot(DATA,enc(d))['periods']))
if __name__=='__main__':unittest.main(verbosity=2)
