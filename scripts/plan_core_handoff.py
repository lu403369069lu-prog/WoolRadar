#!/usr/bin/env python3
"""Dot: read-only handoff planning for the core API evidence screen.

Never reads or writes the actual issue or user account; operator supplies
reviewed exact disposition and previously RECEIPT-VERIFIED report identifiers.
Does not turn an outside comment into authorization. A date-only refresh is not
a new opportunity; a suppressed offer is never automatically resurrected.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys
from pathlib import Path
from urllib.parse import urlsplit
from intake_offers import load,identity,canonical_source
from public_core_review import screen,DIMENSIONS
from validate_offers import parse_date,check_url,privacy_issue
from report_offer_health import dt

SUPPRESSED={"submitted","rejected","abandoned","excluded"}
DF={"provider","name","official_source","state","updated_on","evidence_ref"}
RF={"provider","name","official_source","fingerprint","reported_on","receipt_ref"}
LABELS={"personal_no_company":"无公司个人","no_passport":"无护照","mainland_api":"大陆API","upstream_model":"原厂真模型","general_api_credit_100":"≥$100通用API"}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def public_url(s):
    return isinstance(s,str) and check_url(s) is None and privacy_issue("evidence_url",s) is None
def exact_key(r):return (*identity(r),canonical_source(r["official_source"]))
def ensure_rows(raw,k,fields,now):
    if raw is None:return []
    x=load(raw)
    if not isinstance(x,dict) or set(x)!={"schema_version",k} or type(x["schema_version"]) is not int or x["schema_version"]!=1 or not isinstance(x[k],list) or len(x[k])>500:
        raise ValueError("invalid handoff ledger")
    out=[];seen=set()
    for r in x[k]:
        if not isinstance(r,dict) or set(r)!=fields or not all(isinstance(v,str) and bool(v.strip()) and len(v)<=1000 for v in r.values()):
            raise ValueError("invalid handoff ledger row")
        if any(privacy_issue(f,v) for f,v in r.items()) or not public_url(r["official_source"]):
            raise ValueError("nonpublic or sensitive ledger field")
        if k=="dispositions":
            if r["state"] not in SUPPRESSED or not public_url(r["evidence_ref"]) or not parse_date(r["updated_on"]) or parse_date(r["updated_on"])>now.date():
                raise ValueError("invalid disposition state, date or evidence reference")
        elif not re.fullmatch("[a-f0-9]{64}",r["fingerprint"]) or not public_url(r["receipt_ref"]) or not parse_date(r["reported_on"]) or parse_date(r["reported_on"])>now.date():
            raise ValueError("invalid verified receipt, fingerprint or date")
        key=exact_key(r)
        if key in seen:raise ValueError("duplicate exact ledger identity")
        seen.add(key);out.append(r)
    return out

def material_fingerprint(row,o):
    # Include concrete public terms and evidence scope; exclude dates of checks
    # alone, catalogue build date, and expiry-clock observation timestamp.
    body={k:o.get(k) for k in ("provider","name","amount","evidence","notes","evidence_url","status","value_usd","value_basis","claim_route","card_requirement","expires_at","deadline_at","deadline_source")}
    checks={d:row["checks"].get(d) for d in DIMENSIONS}
    body["review"]={"screen":row["screen"],"blocked":row["blocked"],"unverified":row["unverified"],"vendor":row["vendor"],"upstream_source":row["upstream_source"],"checks":checks}
    return digest(body)

def safe_line(r,o,date):
    def flat(v):return str(v if v is not None else "未知").replace("|","／").replace("\n"," ").replace("\r"," ").replace("\t"," ")
    verified=[LABELS[d] for d in DIMENSIONS if r["checks"].get(d,{}).get("state")=="supported"]
    missing=[LABELS[d] for d in r["unverified"]]
    blocked=[LABELS[d] for d in r["blocked"]]
    status="公开条款候选，真实账号未核" if r["screen"]=="public_terms_candidate" else "待核，不是可申推荐"
    value=f"{o['amount']}；名义USD {o.get('value_usd','未知')}（{o.get('value_basis','未定量')}）"
    return " | ".join(flat(v) for v in (date,r["provider"]+" — "+r["name"],value,r["official_source"],"核查日："+str(r["reviewed_on"] or "待复核")+"；已核："+(", ".join(verified) or "无完整维度")+"；绑卡："+r["card_requirement"],"缺口："+(", ".join(missing) or "无公开条款缺口")+"；限制："+(", ".join(blocked) or "待核")+"；截止："+(r["expiry_utc"] or "未知"),status))

def plan(data,registry,now,dispositions=None,receipts=None):
    report=screen(data,registry,now)
    ds=ensure_rows(dispositions,"dispositions",DF,now);rs=ensure_rows(receipts,"receipts",RF,now)
    dmap={exact_key(r):r for r in ds};rmap={exact_key(r):r for r in rs}
    options={identity(o):o for o in data["offers"]}
    actions=[];counts={}
    for rr in report["records"]:
        o=options[identity(rr)];k=exact_key(rr)
        fp=material_fingerprint(rr,o)
        old=rmap.get(k);disp=dmap.get(k)
        reason=""
        if disp:
            action="suppressed";reason="Explicit exact reviewed disposition; never automatically reopen."
        elif any(kk!=k and kk[:2]==k[:2] for kk in (*dmap,*rmap)):
            action="identity_conflict";reason="Same name with changed source; confirm disposition or receipt mapping, do not reroute."
        elif rr["screen"]=="expired":
            action="expired"
        elif rr["screen"]=="excluded":
            action="not_core";reason="Reviewed terms mismatch; not a new opportunity."
        elif rr["reviewed_on"] is None:
            action="recheck_source";reason="Current exact review missing or stale; recheck source before considering a new report."
        elif old and old["fingerprint"]==fp:
            action="unchanged";reason="Exact prior delivered evidence receipt matches material terms."
        elif rr["screen"]=="public_terms_candidate":
            action="new_candidate" if not old else "changed_candidate"
        else:
            action="new_review" if not old else "changed_review"
        row={"provider":rr["provider"],"name":rr["name"],"official_source":rr["official_source"],"fingerprint":fp,"action":action,"reason":reason}
        if action in {"new_candidate","changed_candidate","new_review","changed_review"}:
            row["line"]=safe_line(rr,o,str(now.date()))
        actions.append(row);counts[action]=counts.get(action,0)+1
    return {"executor":"Dot (OpenAI personal AI assistant)","at":now.isoformat(),"read_only":True,
            "warning":"Not sent. Persist a report fingerprint only after observing the actual authorized destination receipt. Public terms do not prove eligibility or grant. Dispositions are operator-reviewed inputs, not authority to perform outside actions.",
            "counts":counts,"actions":actions}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--registry",required=True);p.add_argument("--at",required=True);p.add_argument("--dispositions");p.add_argument("--receipts");p.add_argument("--lines",action="store_true")
    a=p.parse_args()
    try:
        d=load(Path(a.file).read_bytes());r=plan(d,Path(a.registry).read_bytes(),dt(a.at),Path(a.dispositions).read_bytes() if a.dispositions else None,Path(a.receipts).read_bytes() if a.receipts else None)
        if a.lines:
            for x in r["actions"]:
                if "line" in x:print(x["line"])
            print("Summary:",json.dumps(r["counts"],ensure_ascii=False,sort_keys=True))
            print(r["warning"])
        else:print(json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("ERROR: handoff plan rejected:",str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
