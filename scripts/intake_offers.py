#!/usr/bin/env python3
"""Dot: stage public-source offers, never auto-promote an account claim.

Offline, append-only, fail-closed. This is a review gate, not a website
scraper or a proof that a provider domain is genuine. A human/agent must
first read the official source and explicitly supply reviewed hostnames.
"""
from __future__ import annotations
import argparse, hashlib, json, math, re, sys, unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from validate_offers import validate, parse_date, check_url, unique_object, reject_constant, OFFER_FIELDS, META_FIELDS, VALUE_BASIS, CLAIM_FIELDS, guard_public_auxiliary

PACKET_FIELDS={"base_sha256","reviewed_on","candidates"}
ITEM_FIELDS={"offer","value_usd","value_basis","review_note"}
DROP_TRACKING={"utm_source","utm_medium","utm_term","utm_content","gclid","fbclid"}
def fail(msg): raise ValueError(msg)
def digest(b): return hashlib.sha256(b).hexdigest()
def load(raw): return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
def normalized(s): return unicodedata.normalize("NFC",s.strip()).casefold()
def identity(o): return normalized(o["provider"]),normalized(o["name"])
def canonical_source(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password: fail("bad source URL")
    # Only known tracking keys are disposable. Preserve parameter order and
    # repeats because changing them can change a real campaign identifier.
    def clean_query(text):
        return urlencode([(k,v) for k,v in parse_qsl(text,keep_blank_values=True) if k.casefold() not in DROP_TRACKING],doseq=True)
    q=clean_query(p.query)
    # A plain document anchor is conservatively one source (manual review if
    # disputed). SPA routes and fragment queries may identify distinct offers.
    fragment=""
    if p.fragment.startswith(("/", "!")) or "?" in p.fragment:
        route,sep,fragment_query=p.fragment.partition("?")
        fquery=clean_query(fragment_query) if sep else ""
        fragment=route+("?" + fquery if fquery else "")
    host=p.hostname.casefold();port=p.port
    return urlunsplit(("https",host+(f":{port}" if port not in (None,443) else ""),p.path or "/",q,fragment))
def ensure_fields(obj,fields,label):
    if not isinstance(obj,dict) or set(obj)!=fields: fail(f"{label}: exact fields required")
def review(base_raw, packet_raw, today, trusted_hosts, excluded=()):
    from public_candidate_holds import DEFAULT,validated,reject_pending
    holds=validated(DEFAULT.read_bytes(),today)
    base=load(base_raw);packet=load(packet_raw)
    ensure_fields(packet,PACKET_FIELDS,"packet")
    if packet["base_sha256"]!=digest(base_raw): fail("base SHA-256 mismatch; rebase and re-review")
    checked=parse_date(packet["reviewed_on"])
    if checked is None or checked>today or (today-checked).days>7: fail("review date invalid, future or stale")
    base_errors,_=validate(base,today)
    if base_errors: fail("base needs repair before intake: "+base_errors[0])
    if base["generated_at"]>packet["reviewed_on"]: fail("review packet predates current snapshot")
    incoming=packet["candidates"]
    if not isinstance(incoming,list) or not 1<=len(incoming)<=50: fail("1–50 candidates required")
    hosts=set(h.casefold() for h in trusted_hosts)
    if not hosts: fail("explicit reviewed source host list required")
    excluded={normalized(x) for x in excluded}
    existing={identity(o) for o in base["offers"]}
    sources={(normalized(o["provider"]),canonical_source(o["evidence_url"])) for o in base["offers"]}
    added=[]
    for i,item in enumerate(incoming):
        ensure_fields(item,ITEM_FIELDS,f"candidate {i}")
        o=item["offer"]
        if isinstance(o,dict) and CLAIM_FIELDS & o.keys():ensure_fields(o,OFFER_FIELDS|META_FIELDS|CLAIM_FIELDS,f"offer {i}")
        else:ensure_fields(o,OFFER_FIELDS|META_FIELDS,f"offer {i}")
        if o.get("status")!="pending" or o.get("source_type")!="official_terms" or o.get("source_access")!="public_source": fail(f"candidate {i}: public official-source pending only")
        if o.get("evidence_date")!=packet["reviewed_on"]: fail(f"candidate {i}: evidence_date must equal reviewed_on")
        guard_public_auxiliary(item)
        if not isinstance(item["review_note"],str) or not item["review_note"].strip(): fail(f"candidate {i}: review note required")
        v=item["value_usd"]
        if type(v) not in (int,float) or not 100<=v<=100000000 or not math.isfinite(v): fail(f"candidate {i}: substantiated USD value >=100 required")
        if item["value_basis"] not in VALUE_BASIS: fail(f"candidate {i}: value basis invalid")
        errs,_=validate({**base,"offers":[o]},today)
        if errs: fail(f"candidate {i}: "+errs[0])
        if normalized(o["provider"]) in excluded: fail(f"candidate {i}: excluded provider")
        reject_pending(o,holds)
        for url in (o["evidence_url"],o["deadline_source"]):
            if url is None: continue
            if check_url(url) or urlsplit(url).hostname.casefold() not in hosts: fail(f"candidate {i}: source host not reviewed")
        k=identity(o);u=(normalized(o["provider"]),canonical_source(o["evidence_url"]))
        if k in existing or u in sources: fail(f"candidate {i}: duplicate identity/source; manual review required")
        existing.add(k);sources.add(u);added.append({**o,"value_usd":v,"value_basis":item["value_basis"]})
    output={**base,"generated_at":str(max(parse_date(base["generated_at"]),checked)),"offers":base["offers"]+added}
    for o in output["offers"]:reject_pending(o,holds)
    errors,warnings=validate(output,today)
    if errors: fail("candidate validation failed: "+errors[0])
    if output["offers"][:len(base["offers"])]!=base["offers"]: fail("unexpected historical change")
    payload=(json.dumps(output,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    receipt={"executor":"Dot (OpenAI personal AI assistant)","status":"STAGED_NOT_PUBLISHED","base_sha256":digest(base_raw),"packet_sha256":digest(packet_raw),"candidate_sha256":digest(payload),"reviewed_on":str(checked),"existing_records":len(base["offers"]),"added_pending":len(added),"reviewed_hosts":sorted(hosts),"new_records":[{"provider":x["offer"]["provider"],"name":x["offer"]["name"],"value_usd":x["value_usd"],"value_basis":x["value_basis"],"review_note":x["review_note"],"source":x["offer"]["evidence_url"],**{k:x["offer"][k] for k in sorted(CLAIM_FIELDS) if k in x["offer"]}} for x in incoming],"warnings":warnings}
    return payload,receipt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",required=True);p.add_argument("--packet",required=True);p.add_argument("--output",required=True);p.add_argument("--receipt",required=True)
    p.add_argument("--trusted-host",action="append",required=True);p.add_argument("--exclude",action="append",default=[])
    p.add_argument("--today",default=str(datetime.now(timezone.utc).date()))
    a=p.parse_args(argv)
    inp,packet,out,receipt=map(Path,(a.base,a.packet,a.output,a.receipt))
    try:
        paths=[x.resolve() for x in (inp,packet,out,receipt)]
        if len(set(paths))!=4 or out.exists() or receipt.exists(): fail("input/output paths must be distinct; never overwrite")
        today=parse_date(a.today)
        if today is None: fail("invalid today")
        payload,meta=review(inp.read_bytes(),packet.read_bytes(),today,a.trusted_host,a.exclude)
        # Stage both outputs exclusively, never write the source file or publish.
        created=[]
        try:
            with out.open("xb") as f: created.append(out);f.write(payload)
            with receipt.open("x",encoding="utf-8") as f: created.append(receipt);f.write(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
        except OSError:
            for path in created: path.unlink(missing_ok=True)
            raise
        print(f"STAGED: {meta['added_pending']} new pending, {meta['existing_records']} preserved; no publication")
        return 0
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as e:
        print("REJECTED:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
