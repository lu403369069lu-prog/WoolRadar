"""Build an exact-record-pinned public API documentation snapshot, not a runtime test."""
from __future__ import annotations
import re
from urllib.parse import urlsplit
from screen_public_applicants import load, source_ok
from validate_offers import check_url, parse_date, guard_public_auxiliary
from intake_offers import identity
from review_existing_offers import record_hash

LEVELS=("native_responses","codex_guide","responses_endpoint")
FIELDS={"provider","name","record_sha256","level","reviewed_on","source_url","scope"}
HOSTS={
    "Inference.net":{"docs.inference.net"},
    "Requesty":{"docs.requesty.ai"},
    "OpenRouter":{"openrouter.ai","www.openrouter.ai"},
    "Runware":{"runware.ai"},
    "Sail Research":{"docs.sailresearch.com"},
    "OpenAI":{"developers.openai.com"},
    "Baseten":{"docs.baseten.co"},
    "DGrid":{"docs.dgrid.ai"},
    "Wiro":{"wiro.ai"},
}
def snapshot(data,registry_raw):
    reg=load(registry_raw)
    if not isinstance(reg,dict) or set(reg)!={"schema_version","protocols"} or type(reg["schema_version"]) is not int or reg["schema_version"]!=1 or not isinstance(reg["protocols"],list) or len(reg["protocols"])>500:
        raise ValueError("invalid protocol registry")
    day=parse_date(data["generated_at"])
    offers={identity(o):o for o in data["offers"]}
    seen=set(); out=[]
    for r in reg["protocols"]:
        if not isinstance(r,dict) or set(r)!=FIELDS or not all(isinstance(x,str) and x.strip() and len(x)<=2000 for x in r.values()):
            raise ValueError("invalid protocol record")
        guard_public_auxiliary(r)
        k=identity(r);o=offers.get(k)
        if k in seen or o is None or not source_ok(o):
            raise ValueError("duplicate, missing or nonpublic protocol pin")
        seen.add(k)
        if r["provider"]!=o["provider"] or r["name"]!=o["name"] or not re.fullmatch("[0-9a-f]{64}",r["record_sha256"]) or r["level"] not in LEVELS:
            raise ValueError("invalid protocol identity, pin or level")
        when=parse_date(r["reviewed_on"])
        if not when or when>day or check_url(r["source_url"]) or urlsplit(r["source_url"]).hostname not in HOSTS.get(r["provider"],set()):
            raise ValueError("invalid protocol review date or official source")
        if o["category"] not in ("compute","model-api") or o["status"]!="pending" or not o.get("value_usd") or o["value_usd"]<100 or record_hash(o)!=r["record_sha256"] or (day-when).days>7:
            continue
        out.append(r)
    return {"schema_version":1,"protocols":out}
