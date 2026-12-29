#!/usr/bin/env python3
"""Explicit public-source re-review holds; no automatic closure, reopening or claim."""
from __future__ import annotations
import argparse,json,re,sys,unicodedata
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit,urlunsplit
from validate_offers import check_url,parse_date,unique_object,reject_constant, guard_public_auxiliary

DEFAULT=Path(__file__).with_name("public-candidate-holds.json")
FIELDS={"id","provider_aliases","scope","state","candidate_sources","current_evidence_url","reviewed_on","recheck_on","reason","release_condition"}
STATES={"service_winddown","applications_paused","superseded_value","current_amount_unconfirmed"}
SCOPES={"source_review","provider_review"}
# Current first-party evidence domains pinned for each documented hold.
EVIDENCE_HOSTS={"cline-hosted-credit-winddown":{"docs.cline.bot"},"trelis-paused-grants":{"trelis.com"},"akash-console-legacy-trial":{"akash.network"},"akashml-legacy-inference-credit":{"akashml.com"},"minirouter-startup-paused":{"minirouter.sh"},"asari-initial-credits-claimed":{"docs.google.com"},"atlascloud-oss-current-route-unconfirmed":{"www.atlascloud.ai"},"anyscale-trial-route-conflict":{"www.anyscale.com"},"nebius-builder-mixed-value":{"nebius.com"},"research-software-catalyst-amount-unconfirmed":{"www.schmidtsciences.org"},"gcc-public-fund-form-closed":{"tally.so"},"vonage-startups-form-paused":{"developer.vonage.com"},"hanzo-grant-external-model-credit-unconfirmed":{"docs.hanzo.ai"}}
EVIDENCE_EXACT={"asari-initial-credits-claimed":"https://docs.google.com/forms/d/e/1FAIpQLSfYzaGx6A_4GLOxIr95TMdwt9FVRbwLWSMQWWebvIvvRNcRsg/viewform","gcc-public-fund-form-closed":"https://tally.so/r/44MzEb","vonage-startups-form-paused":"https://developer.vonage.com/en/startups","hanzo-grant-external-model-credit-unconfirmed":"https://docs.hanzo.ai/docs/openapi/billing/get-billing-balance/"}
def decode(raw):return json.loads(raw.decode("utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
def norm(x):return unicodedata.normalize("NFC",x.strip()).casefold()
def source_key(url):
    from intake_offers import canonical_source
    p=urlsplit(canonical_source(url))
    return urlunsplit((p.scheme,p.netloc,p.path.rstrip("/") or "/",p.query,p.fragment))
def validated(raw,as_of):
    if not isinstance(as_of,date):raise ValueError("explicit review date required")
    d=decode(raw)
    if not isinstance(d,dict) or set(d)!={"schema_version","holds"} or type(d["schema_version"]) is not int or d["schema_version"]!=1 or not isinstance(d["holds"],list) or len(d["holds"])>500:raise ValueError("invalid hold registry")
    result=[];ids=set();keys=set()
    for h in d["holds"]:
        if not isinstance(h,dict) or set(h)!=FIELDS or not all(isinstance(h[x],str) and h[x].strip() and len(h[x])<=2000 for x in FIELDS-{"provider_aliases","candidate_sources"}):raise ValueError("invalid hold record")
        guard_public_auxiliary(h)
        if not re.fullmatch("[a-z0-9-]+",h["id"]) or h["id"] in ids or h["scope"] not in SCOPES or h["state"] not in STATES:raise ValueError("invalid/duplicate hold id, scope, state")
        ids.add(h["id"])
        when=parse_date(h["reviewed_on"]);due=parse_date(h["recheck_on"])
        if when is None or due is None or when>as_of or due<when:raise ValueError("invalid hold dates")
        if check_url(h["current_evidence_url"]) or urlsplit(h["current_evidence_url"]).hostname not in EVIDENCE_HOSTS.get(h["id"],set()):raise ValueError("unreviewed current evidence origin")
        if h["id"] in EVIDENCE_EXACT and h["current_evidence_url"]!=EVIDENCE_EXACT[h["id"]]:raise ValueError("unreviewed exact current evidence URL")
        aliases=h["provider_aliases"];sources=h["candidate_sources"]
        if not isinstance(aliases,list) or not aliases or not all(isinstance(x,str) and x.strip() for x in aliases):raise ValueError("invalid provider aliases")
        aliases=[norm(x) for x in aliases]
        if len(set(aliases))!=len(aliases):raise ValueError("duplicate alias")
        if not isinstance(sources,list) or not sources or not all(isinstance(x,str) and not check_url(x) for x in sources):raise ValueError("invalid source")
        source_keys={source_key(x) for x in sources}
        if len(source_keys)!=len(sources) or source_keys&keys:raise ValueError("duplicate held source")
        keys.update(source_keys);result.append((h,set(aliases),source_keys))
    return result
def matches(offer,holds):
    provider=norm(offer["provider"]);source=source_key(offer["evidence_url"])
    return [h for h,aliases,sources in holds if source in sources or (h["scope"]=="provider_review" and provider in aliases)]
def reject_pending(offer,holds):
    # Dead and previously verified history are never erased by a hold.
    if offer.get("status")!="pending" or offer.get("source_type")!="official_terms" or offer.get("source_access")!="public_source":return
    for h in matches(offer,holds):raise ValueError(f"public candidate held for manual re-review: {h['id']}; {h['current_evidence_url']}")
def report(data,raw,as_of):
    holds=validated(raw,as_of)
    for offer in data["offers"]:reject_pending(offer,holds)
    return {"executor":"Dot (OpenAI personal AI assistant)","mode":"PUBLIC_SOURCE_REVIEW_HOLDS_NOT_ELIGIBILITY","as_of":str(as_of),"catalogue_conflict_count":0,"hold_count":len(holds),"holds":[{"id":h["id"],"state":h["state"],"current_source":h["current_evidence_url"],"review_due":as_of>=parse_date(h["recheck_on"]),"hold_remains":True,"reason":h["reason"],"release_condition":h["release_condition"]} for h,_,_ in holds],"note":"Re-check date never lifts a hold; newer authoritative evidence and explicit review required. Not a complete provider blacklist, no claims or automatic mutation."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("catalogue");p.add_argument("--registry",default=str(DEFAULT));p.add_argument("--as-of",required=True);a=p.parse_args()
    try:print(json.dumps(report(decode(Path(a.catalogue).read_bytes()),Path(a.registry).read_bytes(),parse_date(a.as_of)),indent=2,ensure_ascii=False));return 0
    except (OSError,ValueError,TypeError,KeyError) as e:print("REJECTED:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
