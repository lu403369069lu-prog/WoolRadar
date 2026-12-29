"""Exact-record public mainland-China constraint reviews, not applicant eligibility."""
from __future__ import annotations
import re
from intake_offers import identity,load
from review_existing_offers import record_hash
from validate_offers import parse_date, guard_public_auxiliary

# Exact first-party source paths and the narrow type of evidence each supports.
# Do not infer a general access ban from billing or end-use restrictions.
RULES={
 "OpenAI":("service_unavailable","https://help.openai.com/en/articles/7947663-chatgpt-and-openai-api-supported-countries-and-territories"),
 "DGrid":("service_not_listed","https://docs.dgrid.ai/ai-gateway/supported-regions"),
 "Lambda":("purchase_region_not_listed","https://docs.lambda.com/platform/troubleshooting-billing-issues/"),
 "AMD":("end_use_restricted","https://www.amd.com/zh-cn/developer/resources/cloud-access/amd-developer-cloud.html"),
}
LABELS={
 "service_unavailable":"Official service unavailable / 官方服务不支持",
 "service_not_listed":"Absent from supported service list / 未列入服务支持地区",
 "purchase_region_not_listed":"Absent from supported purchase list / 未列入购买地区",
 "end_use_restricted":"Specific export/end-use limits / 特定出口及用途限制",
}
FIELDS={"provider","name","record_sha256","kind","reviewed_on","source_url","scope"}
def snapshot(data,raw):
 reg=load(raw)
 if not isinstance(reg,dict) or set(reg)!={"schema_version","reviews"} or type(reg["schema_version"]) is not int or reg["schema_version"]!=1 or not isinstance(reg["reviews"],list) or len(reg["reviews"])>500:
  raise ValueError("invalid region registry")
 offers={identity(o):o for o in data["offers"]};seen=set();out=[];day=parse_date(data["generated_at"])
 for r in reg["reviews"]:
  if not isinstance(r,dict) or set(r)!=FIELDS or not all(isinstance(v,str) and v.strip() and len(v)<=2000 for v in r.values()):raise ValueError("invalid region row")
  guard_public_auxiliary(r)
  key=identity(r);o=offers.get(key);rule=RULES.get(r["provider"])
  if key in seen or o is None or o["provider"]!=r["provider"] or o["name"]!=r["name"] or not re.fullmatch("[0-9a-f]{64}",r["record_sha256"]) or rule!=(r["kind"],r["source_url"]) or o["source_type"]!="official_terms" or o["source_access"]!="public_source":
   raise ValueError("invalid region identity, source, scope or pin")
  seen.add(key);when=parse_date(r["reviewed_on"])
  if not when or when>day:raise ValueError("invalid region review date")
  if o["status"]!="pending" or not o.get("value_usd") or o["value_usd"]<100 or record_hash(o)!=r["record_sha256"] or (day-when).days>7:continue
  out.append(r)
 return {"schema_version":1,"reviews":out}
