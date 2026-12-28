#!/usr/bin/env python3
"""Offline arithmetic/provenance check of price-equivalent records, never a cash total."""
from __future__ import annotations
import argparse, json, re, sys
from decimal import Decimal, localcontext
from pathlib import Path
from urllib.parse import urlsplit
from validate_offers import check_url,parse_date
from screen_public_applicants import load,source_ok
from review_existing_offers import record_hash
from intake_offers import identity

ROW={"provider","name","record_sha256","reviewed_on","quantity_unit","horizon","rate_source","term_source","scenario","alternatives"}
SCENARIO={"quantity","multiplier","rate_usd","rate_unit_count","value_usd","condition"}
HOSTS={"Keenable":{"docs.keenable.ai"},"Massive":{"www.joinmassive.com"},"Byteful":{"byteful.com"},"Firecrawl":{"www.firecrawl.dev","firecrawl.dev"},"OpenAI":{"developers.openai.com","help.openai.com"}}
HORIZONS={"monthly_reference","initial_six_month_term","30_day_reference"}
def number(v):
    if not isinstance(v,str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?",v):raise ValueError("decimal string required")
    d=Decimal(v)
    if not d.is_finite() or d<=0:raise ValueError("positive finite number required")
    return d
def equation(s):
    if not isinstance(s,dict) or set(s)!=SCENARIO or not isinstance(s["condition"],str) or not s["condition"].strip():raise ValueError("invalid scenario")
    q,m,rate,unit,val=(number(s[x]) for x in ("quantity","multiplier","rate_usd","rate_unit_count","value_usd"))
    if m!=m.to_integral_value() or q!=q.to_integral_value() or unit!=unit.to_integral_value():raise ValueError("count must be integral")
    with localcontext() as ctx:
        ctx.prec=50
        # Do not use binary floats or round a below-threshold amount upward.
        computed=q*m*rate/unit
    if computed!=val:raise ValueError("formula mismatch")
    return {"formula":f"{q} × {m} × US${rate} / {unit}","scenario_value_usd":str(val),"condition":s["condition"],"below_100":val<100}
def reviewed(data,reg,as_of):
    if not isinstance(reg,dict) or set(reg)!={"schema_version","formulas"} or type(reg["schema_version"]) is not int or reg["schema_version"]!=1 or not isinstance(reg["formulas"],list):raise ValueError("invalid registry")
    eligible={identity(o):o for o in data["offers"] if o.get("value_basis")=="price_equivalent" and o["status"]=="pending" and source_ok(o)}
    seen=set();rows=[]
    for r in reg["formulas"]:
        if not isinstance(r,dict) or set(r)!=ROW or not all(isinstance(r[x],str) and r[x].strip() for x in ROW-{"scenario","alternatives"}):raise ValueError("invalid row fields")
        k=identity(r);o=eligible.get(k)
        if k in seen or o is None or r["provider"]!=o["provider"] or r["name"]!=o["name"] or r["record_sha256"]!=record_hash(o):raise ValueError("duplicate, missing or changed value record")
        seen.add(k)
        date=parse_date(r["reviewed_on"])
        if date is None or date>as_of or r["horizon"] not in HORIZONS:raise ValueError("invalid date/horizon")
        for x in ("rate_source","term_source"):
            u=r[x]
            if check_url(u) or urlsplit(u).hostname not in HOSTS.get(o["provider"],set()):raise ValueError("unreviewed pricing/terms origin")
        result=equation(r["scenario"])
        if Decimal(result["scenario_value_usd"])!=Decimal(str(o["value_usd"])) or result["below_100"]:raise ValueError("catalogue nominal value mismatch")
        if not isinstance(r["alternatives"],list) or len(r["alternatives"])>10:raise ValueError("invalid alternatives")
        alt=[equation(a) for a in r["alternatives"]]
        rows.append({"provider":o["provider"],"name":o["name"],"record_sha256":r["record_sha256"],"horizon":r["horizon"],"quantity_unit":r["quantity_unit"],"reviewed_on":r["reviewed_on"],"stale":(as_of-date).days>7,"rate_source":r["rate_source"],"term_source":r["term_source"],"ranked_scenario":result,"alternative_scenarios_not_ranked":alt,"account_entitlement":"not_established"})
    if seen!=set(eligible):raise ValueError("missing price-equivalent formula evidence")
    return {"executor":"Dot (OpenAI personal AI assistant)","mode":"REFERENCE_ARITHMETIC_ONLY","as_of":str(as_of),"count":len(rows),"rows":rows,"note":"No sum across unequal periods, no grant approval, no claim, no account balance. Source review remains manual; stale arithmetic is not live terms verification."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalogue");p.add_argument("--registry",required=True);p.add_argument("--as-of",required=True)
    a=p.parse_args()
    try:
        print(json.dumps(reviewed(load(Path(a.catalogue).read_bytes()),load(Path(a.registry).read_bytes()),parse_date(a.as_of)),ensure_ascii=False,indent=2));return 0
    except (ValueError,TypeError,KeyError,OSError,ArithmeticError) as e:print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
