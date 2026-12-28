"""Dot: validate real UTC day boundary independent of process local timezone."""
import copy,json,os,pathlib,subprocess,sys,tempfile,unittest
from datetime import datetime,timezone,timedelta
ROOT=pathlib.Path(__file__).resolve().parents[1]
TEST_DATA=json.loads((ROOT/'scripts/fixtures/offer-status-20261228.json').read_text())
class TestUTC(unittest.TestCase):
 def run_cli(self, tz, generated, extra=()):
  data=copy.deepcopy(TEST_DATA)
  for o in data['offers']:
   o.update(status='dead',expires_at=None,deadline_at=None,deadline_source=None,evidence_date=generated,evidence='Historical test fixture')
  data['generated_at']=generated
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t)/'offers.json';p.write_text(json.dumps(data))
   return subprocess.run([sys.executable,str(ROOT/'scripts/validate_offers.py'),str(p),*extra],env={**os.environ,'TZ':tz},capture_output=True,text=True)
 def test_default_utc_even_when_local_yesterday(self):
  utc=str(datetime.now(timezone.utc).date())
  for tz in ('Etc/GMT+12','Pacific/Kiritimati'):
   with self.subTest(tz=tz):
    r=self.run_cli(tz,utc);self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertIn('today='+utc,r.stdout)
 def test_default_rejects_utc_tomorrow_in_both_timezones(self):
  tomorrow=str(datetime.now(timezone.utc).date()+timedelta(days=1))
  for tz in ('Etc/GMT+12','Pacific/Kiritimati'):
   with self.subTest(tz=tz):
    r=self.run_cli(tz,tomorrow);self.assertEqual(r.returncode,1,r.stdout+r.stderr);self.assertIn('in the future',r.stdout)
 def test_explicit_today_still_works(self):
  r=self.run_cli('Etc/GMT+12','2026-12-28',('--today','2026-12-28'));self.assertEqual(r.returncode,0,r.stdout+r.stderr)
if __name__=='__main__':unittest.main(verbosity=2)
