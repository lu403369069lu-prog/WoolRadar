#!/usr/bin/env python3
"""Dot: read-only freshness and deadline report for existing offer records."""
import argparse, json, sys
from datetime import datetime,date,timedelta,timezone
from pathlib import Path
from validate_offers import validate, unique_object, reject_constant, META_FIELDS
def dt(value):
    x=datetime.fromisoformat(value.replace("Z","+00:00"))
    if x.tzinfo is None: raise ValueError("explicit timezone required")
    return x.astimezone(timezone.utc)
def cutoff(o):
    if o.get("deadline_at"): return dt(o["deadline_at"])
    if o.get("expires_at"): return datetime.combine(date.fromisoformat(o["expires_at"])+timedelta(days=1),datetime.min.time(),timezone.utc)
    return None
def health(o,now,threshold=7):
    end=cutoff(o)
    tried=o.get("evidence_date")
    age=(now.date()-date.fromisoformat(tried)).days if tried else None
    if o["status"]=="dead": state="historical_dead"
    elif end is not None and now>=end: state="expired_by_known_deadline"
    elif age is None or age<0: state="evidence_date_unknown_or_invalid"
    elif age>threshold: state="recheck_evidence"
    elif o["status"]=="pending" and o.get("source_type")=="official_terms": state="official_terms_read_not_claimed"
    elif o["status"]=="verified":state="historical_claim_not_current_guarantee"
    else:state="pending"
    return {"provider":o["provider"],"name":o["name"],"recorded_status":o["status"],"health":state,"evidence_age_days":age,"deadline_utc":end.isoformat() if end else None,"deadline_within_7d":o["status"]!="dead" and end is not None and now<end<=now+timedelta(days=7)}
def report(data,now):
    errors,warnings=validate(data,now.date(),report_expired=True)
    if errors: raise ValueError(errors[0])
    if any(not META_FIELDS.issubset(o) for o in data["offers"]): raise ValueError("structured source metadata required")
    r=[health(o,now) for o in data["offers"]]
    counts={x:sum(i["health"]==x for i in r) for x in sorted({i["health"] for i in r})}
    return {"executor":"Dot (OpenAI personal AI assistant)","at":now.isoformat(),"read_only":True,
            "summary":counts,"upcoming":[i["name"] for i in r if i["deadline_within_7d"]],
            "warnings":warnings,"records":r}
def main():
    p=argparse.ArgumentParser();p.add_argument("file");p.add_argument("--at",required=True);p.add_argument("--fail-unresolved-expiry",action="store_true",help="emit report and exit 1 if an active record passed a known cutoff");a=p.parse_args()
    try:
        now=dt(a.at);data=json.loads(Path(a.file).read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
        result=report(data,now)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(a.fail_unresolved_expiry and result["summary"].get("expired_by_known_deadline",0)>0)
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
