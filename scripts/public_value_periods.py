"""Explicit review of the time basis of a nominal value, not a cash forecast."""
from __future__ import annotations
from intake_offers import identity,load
from review_existing_offers import record_hash
from validate_offers import parse_date, guard_public_auxiliary
import re
LABELS={
 "award_total":"Advertised total grant/credit (not monthly) / 单次总额",
 "monthly_allowance":"Monthly allowance/value (not annual) / 月度额度",
 "fixed_subscription":"Fixed-duration subscription value / 固定订阅期",
 "monthly_scenario":"Calculated 30-day usage scenario / 30天假设",
 "monthly_price_reference":"Monthly list price only; award duration unknown / 月价参考",
}
FIELDS={"provider","name","record_sha256","period","review_note"}
def snapshot(data,raw):
 reg=load(raw)
 if not isinstance(reg,dict) or set(reg)!={"schema_version","periods"} or type(reg["schema_version"]) is not int or reg["schema_version"]!=1 or not isinstance(reg["periods"],list) or len(reg["periods"])>500:raise ValueError("invalid period registry")
 offers={identity(o):o for o in data["offers"]};seen=set();out=[]
 for r in reg["periods"]:
  if not isinstance(r,dict) or set(r)!=FIELDS or not all(isinstance(v,str) and v.strip() and len(v)<=2000 for v in r.values()):raise ValueError("invalid period row")
  guard_public_auxiliary(r)
  k=identity(r);o=offers.get(k)
  if k in seen or o is None or r["provider"]!=o["provider"] or r["name"]!=o["name"] or r["period"] not in LABELS or not re.fullmatch(r"[a-f0-9]{64}",r["record_sha256"]):raise ValueError("invalid period identity, kind or pin")
  seen.add(k)
  if o["source_type"]!="official_terms" or o["source_access"]!="public_source" or o["status"]!="pending" or not o.get("value_usd") or o["value_usd"]<100 or record_hash(o)!=r["record_sha256"]:continue
  out.append(r)
 return {"schema_version":1,"periods":out}
