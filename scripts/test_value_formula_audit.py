import copy,json,pathlib,unittest
from datetime import date
from value_formula_audit import equation,reviewed,number
ROOT=pathlib.Path(__file__).resolve().parents[1]
F=json.loads((ROOT/"scripts/fixtures/value-formula-20261228.json").read_text())
def run(data=None,reg=None,day=date(2026,12,28)):return reviewed(F["data"] if data is None else data,F["registry"] if reg is None else reg,day)
class AuditTests(unittest.TestCase):
 def test_actual_five_values(self):
  o=run();self.assertEqual(o["count"],5);self.assertNotIn("total",o)
  self.assertEqual({r["provider"]:r["ranked_scenario"]["scenario_value_usd"] for r in o["rows"]},{"Keenable":"400","Massive":"3200","Firecrawl":"149.75","OpenAI":"300","Byteful":"437.5"})
 def test_lower_alternatives_not_ranked(self):
  o=run();d={r["provider"]:r for r in o["rows"]};self.assertEqual([a["scenario_value_usd"] for a in d["Keenable"]["alternative_scenarios_not_ranked"]],["4"])
  self.assertEqual([a["scenario_value_usd"] for a in d["OpenAI"]["alternative_scenarios_not_ranked"]],["75","30"]);self.assertTrue(all(a["below_100"] for x in d.values() for a in x["alternative_scenarios_not_ranked"]))
 def test_decimal_arithmetic(self):
  s=F["registry"]["formulas"][-1]["scenario"];self.assertEqual(equation(s)["scenario_value_usd"],"437.5")
 def test_wrong_formula_value(self):
  s=copy.deepcopy(F["registry"]["formulas"][0]["scenario"]);s["value_usd"]="401"
  with self.assertRaisesRegex(ValueError,"formula mismatch"):equation(s)
 def test_bad_numeric_inputs(self):
  for v in ["-1","NaN","1e5","Infinity","0","01","1.0000001",1,True,None]:
   with self.assertRaises(ValueError):number(v)
 def test_fractional_count(self):
  s=copy.deepcopy(F["registry"]["formulas"][0]["scenario"]);s["multiplier"]="1.5"
  with self.assertRaises(ValueError):equation(s)
 def test_record_change_rejected(self):
  d=copy.deepcopy(F["data"]);d["offers"][0]["notes"]+=" changed"
  with self.assertRaisesRegex(ValueError,"changed"):run(d)
 def test_missing_and_duplicate_rows(self):
  r=copy.deepcopy(F["registry"]);r["formulas"].pop()
  with self.assertRaisesRegex(ValueError,"missing"):run(reg=r)
  r=copy.deepcopy(F["registry"]);r["formulas"].append(r["formulas"][0])
  with self.assertRaisesRegex(ValueError,"duplicate"):run(reg=r)
 def test_nonpublic_pin_rejected(self):
  d=copy.deepcopy(F["data"]);d["offers"][0]["source_access"]="private_record"
  with self.assertRaises(ValueError):run(d)
 def test_wrong_source(self):
  r=copy.deepcopy(F["registry"]);r["formulas"][0]["rate_source"]="https://example.com"
  with self.assertRaisesRegex(ValueError,"origin"):run(reg=r)
 def test_stale_and_future(self):
  self.assertTrue(all(x["stale"] for x in run(day=date(2027,1,5))["rows"]))
  with self.assertRaises(ValueError):run(day=date(2026,12,27))
 def test_bad_horizon(self):
  r=copy.deepcopy(F["registry"]);r["formulas"][0]["horizon"]="lifetime_cash"
  with self.assertRaises(ValueError):run(reg=r)
 def test_no_below_threshold_round_up(self):
  s={"quantity":"1","multiplier":"1","rate_usd":"99.999","rate_unit_count":"1","value_usd":"100","condition":"synthetic"}
  with self.assertRaises(ValueError):equation(s)
 def test_value_pin_without_source_refresh_rejected(self):
  d=copy.deepcopy(F["data"]);d["offers"][0]["value_usd"]=401
  r=copy.deepcopy(F["registry"])
  from review_existing_offers import record_hash
  r["formulas"][0]["record_sha256"]=record_hash(d["offers"][0])
  with self.assertRaisesRegex(ValueError,"nominal value mismatch"):run(d,r)
if __name__=="__main__":unittest.main(verbosity=2)
