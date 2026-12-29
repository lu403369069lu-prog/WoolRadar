#!/usr/bin/env python3
"""Stage explicit public prerequisite reviews, never account eligibility or publication."""
from __future__ import annotations
import argparse, copy, hashlib, json, sys
from pathlib import Path
from intake_offers import identity
from review_existing_offers import record_hash
from report_offer_health import dt
from screen_public_applicants import screen, load, ROUTES
from validate_offers import guard_public_auxiliary

PACKET={"catalogue_sha256","registry_sha256","reviewed_at","reviews"}
REVIEW={"provider","name","record_sha256","previous_route_sha256","applicant_route","public_condition","source_url","review_note"}
def digest(raw):return hashlib.sha256(raw).hexdigest()
def reject(msg):raise ValueError(msg)
def stage(base_raw,registry_raw,packet_raw,now):
    if now.tzinfo is None:reject("explicit timezone required")
    now=dt(now.isoformat())
    base,registry,packet=load(base_raw),load(registry_raw),load(packet_raw)
    if not isinstance(packet,dict) or set(packet)!=PACKET:reject("invalid review packet fields")
    if packet["catalogue_sha256"]!=digest(base_raw) or packet["registry_sha256"]!=digest(registry_raw):reject("catalogue or registry changed; re-review")
    reviewed=dt(packet["reviewed_at"])
    if reviewed>now or (now-reviewed).total_seconds()>7*86400 or reviewed.date().isoformat()<base["generated_at"]:reject("future, stale or predating review")
    before=screen(base_raw,registry_raw,now)
    current={identity(x):x for x in before["records"]}
    reviews=packet["reviews"]
    if not isinstance(reviews,list) or not 1<=len(reviews)<=50:reject("1–50 reviews required")
    out=copy.deepcopy(registry);positions={identity(r):i for i,r in enumerate(out["routes"])}
    events=[];seen=set()
    for i,r in enumerate(reviews):
        if not isinstance(r,dict) or set(r)!=REVIEW:reject(f"review {i}: invalid fields")
        if not all(isinstance(r[k],str) and r[k].strip() and len(r[k])<=2000 for k in REVIEW-{"previous_route_sha256"}):reject(f"review {i}: invalid text")
        guard_public_auxiliary(r)
        if r["applicant_route"] not in ROUTES[:-1]:reject(f"review {i}: invalid route")
        k=identity(r)
        if k in seen or k not in current:reject(f"review {i}: duplicate or not current public pending >=100")
        seen.add(k);offer=current[k]
        if r["record_sha256"]!=offer["record_sha256"] or r["source_url"]!=offer["public_source"]:reject(f"review {i}: record or source changed")
        # Exact displayed identity, not a near-match prepared manually.
        if r["provider"]!=offer["provider"] or r["name"]!=offer["name"]:reject(f"review {i}: canonical identity mismatch")
        pos=positions.get(k);prior=out["routes"][pos] if pos is not None else None
        expected=record_hash(prior) if prior else None
        if r["previous_route_sha256"]!=expected:reject(f"review {i}: previous route changed")
        new={name:r[name] for name in ("provider","name","record_sha256","applicant_route","public_condition")}
        if prior==new:reject(f"review {i}: no meaningful metadata change")
        if pos is None:
            positions[k]=len(out["routes"]);out["routes"].append(new)
        else:out["routes"][pos]=new
        events.append({"provider":r["provider"],"name":r["name"],"previous_route_sha256":expected,"candidate_route_sha256":record_hash(new),"record_sha256":r["record_sha256"],"applicant_route":r["applicant_route"],"public_source":r["source_url"],"review_note":r["review_note"]})
    candidate=(json.dumps(out,ensure_ascii=False,indent=2)+"\n").encode()
    after=screen(base_raw,candidate,now)
    classified={identity(x):x for x in after["records"]}
    if any(classified[identity(e)]["applicant_route"]!=e["applicant_route"] for e in events):reject("candidate classification failed")
    return candidate,{"executor":"Dot (OpenAI personal AI assistant)","mode":"STAGED_PUBLIC_ROUTE_REVIEW_NOT_ELIGIBILITY","catalogue_sha256":digest(base_raw),"base_registry_sha256":digest(registry_raw),"packet_sha256":digest(packet_raw),"candidate_registry_sha256":digest(candidate),"reviewed_at":reviewed.isoformat(),"events":events,"scope":"No source verification by this tool; operator-reviewed public metadata only. Catalogue evidence dates, status and account eligibility unchanged."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("catalogue","registry","packet","output","receipt","at"):p.add_argument("--"+arg,required=True)
    a=p.parse_args()
    try:
        base,registry,packet,out,receipt=map(Path,(a.catalogue,a.registry,a.packet,a.output,a.receipt))
        if len({x.resolve() for x in (base,registry,packet,out,receipt)})!=5 or out.exists() or receipt.exists():reject("distinct paths; never overwrite")
        payload,meta=stage(base.read_bytes(),registry.read_bytes(),packet.read_bytes(),dt(a.at))
        created=[]
        try:
            with out.open("xb") as f:created.append(out);f.write(payload)
            with receipt.open("x",encoding="utf-8") as f:created.append(receipt);f.write(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
        except OSError:
            for x in created:x.unlink(missing_ok=True)
            raise
        print("STAGED",len(meta["events"]),"public applicant reviews; no publication")
        return 0
    except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("REJECTED:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
