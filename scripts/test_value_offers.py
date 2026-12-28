#!/usr/bin/env python3
"""Dot: CLI and data migration checks for reviewed nominal amounts."""
import copy, json, pathlib, subprocess, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
VALUE=json.loads((ROOT/'scripts/fixtures/offer-value-20261228.json').read_text())
OLD=json.loads((ROOT/'scripts/fixtures/offer-health-20261228.json').read_text())
FIELDS={"value_usd","value_basis"}
class T(unittest.TestCase):
 def cli(self,d,expected):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t)/"offers.json";p.write_text(json.dumps(d),encoding="utf-8")
   r=subprocess.run([sys.executable,str(ROOT/'scripts/validate_offers.py'),str(p),"--today","2026-12-28"],capture_output=True,text=True)
   self.assertEqual(r.returncode,expected,r.stdout+r.stderr);self.assertNotIn("Traceback",r.stderr)
 def mutate(self,fn,expected=1):
  d=copy.deepcopy(VALUE);fn(d["offers"][7]);self.cli(d,expected)
 def test_valid_new(self):self.cli(VALUE,0)
 def test_legacy_schema(self):self.cli(OLD,0)
 def test_migration_preserves_all_original_fields(self):
  self.assertEqual([{k:v for k,v in o.items() if k not in FIELDS} for o in VALUE["offers"]],OLD["offers"])
 def test_only_receipt_sourced_values(self):
  self.assertEqual({o["provider"]:(o["value_usd"],o["value_basis"]) for o in VALUE["offers"] if "value_usd" in o},{"Keenable":(400,"price_equivalent"),"Inference.net":(10000,"reviewed_maximum"),"OpenHands":(100,"reviewed_credit"),"Devin":(200,"direct_credit")})
 def test_partial_amount(self):self.mutate(lambda o:o.pop("value_basis"))
 def test_partial_basis(self):self.mutate(lambda o:o.pop("value_usd"))
 def test_null_pair(self):self.mutate(lambda o:o.update(value_usd=None,value_basis=None),0)
 def test_unpaired_null(self):self.mutate(lambda o:o.update(value_usd=None))
 def test_negative(self):self.mutate(lambda o:o.update(value_usd=-100))
 def test_zero(self):self.mutate(lambda o:o.update(value_usd=0))
 def test_huge_integer(self):self.mutate(lambda o:o.update(value_usd=10**1000))
 def test_nan(self):self.mutate(lambda o:o.update(value_usd=float("nan")),2)
 def test_infinity(self):self.mutate(lambda o:o.update(value_usd=float("inf")),2)
 def test_bad_basis(self):self.mutate(lambda o:o.update(value_basis="cash"))
 def test_wrong_amount_type(self):self.mutate(lambda o:o.update(value_usd="100"))
 def test_bool(self):self.mutate(lambda o:o.update(value_usd=True))
 def test_legacy_with_ranked_value_missing_provenance(self):
  def strip(o):
   for name in ["source_type","source_access","evidence_date","category","deadline_at","deadline_source"]:o.pop(name)
  self.mutate(strip)
if __name__=="__main__":unittest.main(verbosity=2)
