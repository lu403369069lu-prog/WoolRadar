#!/usr/bin/env python3
"""Dot: synchronize static fallback and JSON snapshot without external access."""
import argparse,hashlib,html,json,re
from datetime import datetime,timezone
from pathlib import Path
from screen_public_applicants import screen
from report_offer_health import dt
from public_protocols import snapshot as protocol_snapshot
from public_value_periods import snapshot as period_snapshot,LABELS
from public_candidate_holds import validated as validate_holds,reject_pending
from public_region_reviews import snapshot as region_snapshot, LABELS as REGION_LABELS
from public_core_review import screen as core_screen
from review_existing_offers import record_hash

def esc(x):return html.escape(str(x),quote=True)
SOURCE={"first_hand":"First-hand test / 历史实测","account_decision":"Account or decision record / 账户或决定","official_terms":"Official terms / 官方条款","unverified":"Unverified / 待核"}
ACCESS={"private_record":"Evidence on file; public link is a reference","login_required":"Evidence requires login; not publicly reproducible","public_source":"Public source","unknown":"Access not established"}
VALUE={"direct_credit":"Advertised credit","price_equivalent":"Usage equivalent","reviewed_credit":"Credit subject to approval","reviewed_maximum":"Approval-based maximum","subscription_value":"Subscription value","typical_lower_reference":"Typical award lower reference"}
ROUTES={"signup":"New signup","account_verification":"Signup + verification","business_email":"Eligible business email","existing_subscription":"Existing eligible subscription","eligible_account_opt_in":"Eligible API account + data-sharing opt-in","reviewed_project":"Project review","reviewed_application":"Application review","reviewed_startup":"Startup review","reviewed_research":"Research proposal & eligibility","backed_startup":"VC / accelerator backing"}
CARDS={"not_required":"No card in published terms","required":"Card required by terms","conditional":"Card depends on conditions","unknown":"Card requirement unconfirmed"}
CAT={"ai-credits":"AI / API (unclassified)","model-api":"Model inference API / 模型推理","search-api":"Search & research API / 搜索研究","coding-agent":"Coding agent / 编程代理","compute":"Cloud compute / 算力","voice-api":"Voice API / 语音","residential-ip":"Residential IP","games":"Games","community":"Community","other":"Other"}
def render(data,periods=None,regions=None):
    cards=[]
    period_map={(r["provider"],r["name"]):r["period"] for r in (periods or {}).get("periods",[])}
    region_map={(r["provider"],r["name"]):r for r in (regions or {}).get("reviews",[])}
    for o in data["offers"]:
        status=o["status"];badge="已失效 Dead" if status=="dead" else "历史记录 Historical record";kind="dead" if status=="dead" else "pending"
        exp=("Official campaign cutoff: "+o["deadline_at"].replace("T"," ").replace("Z"," UTC")+" (individual offers may expire sooner)") if o["deadline_at"] else ("Date only: "+o["expires_at"]+" (time unknown; UTC day-end used)" if o["expires_at"] else "Unknown / no confirmed deadline")
        link=f' <a href="{esc(o["deadline_source"])}">official deadline source</a>' if o["deadline_source"] else ""
        nominal=(VALUE[o["value_basis"]]+": US$"+f'{o["value_usd"]:,.2f}'.rstrip("0").rstrip(".")+" · not a claimed balance; see conditions") if o.get("value_usd") is not None else "Unranked: no reviewed numerical value / 未定量"
        period=LABELS.get(period_map.get((o["provider"],o["name"])),"Period unreviewed / 时段待核") if o.get("value_usd") is not None else "Outside current public review"
        claim=(ROUTES[o["claim_route"]]+" · "+CARDS[o["card_requirement"]]+" · eligibility not established") if "claim_route" in o else "Claim route / card terms unclassified"
        rr=region_map.get((o["provider"],o["name"]))
        region_line=f'<p class="meta region-constraint">Mainland China / 中国大陆: {esc(REGION_LABELS[rr["kind"]])} · {esc(rr["scope"])} · static review {esc(rr["reviewed_on"])} UTC; check current terms · <a href="{esc(rr["source_url"])}" rel="noopener noreferrer">Official region source</a></p>' if rr else ""
        cards.append(f'''<article class="offer">
<h2>{esc(o["name"])} <span class="badge {kind}">{badge}</span></h2>
<p class="meta">{esc(o["provider"])} · {esc(o["amount"])} · {esc(CAT[o["category"]])}</p>
<p class="meta nominal-value">{esc(nominal)}</p>
<p class="meta value-period">Value period: {esc(period)}</p>
<p class="meta claim-requirements">{esc(claim)}</p>
<p class="source-type">Source: {esc(SOURCE[o["source_type"]])} · Evidence date: {esc(o["evidence_date"] or "unknown")} · {esc(ACCESS[o["source_access"]])}</p>
<p class="expiry">Expiry: {esc(exp)}{link}</p>
{region_line}
<p class="meta">Evidence age: calculate on page load; static record does not confirm current availability.</p>
<p class="meta">Recorded status: {esc(status)}; current availability not checked.</p>
<details class="offer-details" open>
<summary>Full evidence, limitations and source / 完整证据与限制（申请前必读）</summary>
<p class="evidence">Evidence: {esc(o["evidence"])}</p>
<p class="meta">{esc(o["notes"])} <a href="{esc(o["evidence_url"])}">source / reference</a></p>
</details>
</article>''')
    # prevent escaping the raw script-text container, even with hostile values
    snapshot=json.dumps(data,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return "\n".join(cards),snapshot
def render_holds(raw,as_of,data):
    # Public-only evidence pointers, never historical claim links or account records.
    holds=validate_holds(raw,as_of)
    for o in data["offers"]:reject_pending(o,holds)
    labels={"service_winddown":"Service winddown / 服务退役","applications_paused":"Applications paused / 暂停申请","superseded_value":"Older value superseded / 旧额度已更新","current_amount_unconfirmed":"Current route or amount unconfirmed / 现行额度或入口未核实"}
    scope={"provider_review":"Known provider aliases require review / 已知提供方别名需复核","source_review":"Specific historical sources only / 仅特定旧来源"}
    rows=[]
    for h,_,_ in holds:
        rows.append(f'<li class="hold-entry"><strong>{esc(h["provider_aliases"][0])}</strong> · {esc(labels[h["state"]])}<br><small>{esc(scope[h["scope"]])}</small><p>{esc(h["reason"])}</p><p class="meta">Reviewed / 核查：<time>{esc(h["reviewed_on"])}</time> · Recheck target / 复核计划：<time>{esc(h["recheck_on"])}</time> (not reopening / 非恢复日期)</p><p class="meta">Release requires / 解除条件：{esc(h["release_condition"])} <a href="{esc(h["current_evidence_url"])}" rel="noopener noreferrer">Current evidence / 当前证据</a></p></li>')
    return f'<details id="source-holds" class="shortlist" aria-label="Source review holds"><summary><strong>Not ranked / 暂不推荐：{len(rows)} source review holds</strong></summary><p class="meta">Independent of the offers list and shortlist. These public-source review holds are not a universal provider blacklist or a claim of cancellation. A recheck date alone never releases a hold. / 单独显示，不计入候选或导出；复核日不等于恢复日期。</p><ol id="hold-list">{"".join(rows)}</ol></details>'
def applicant_snapshot(base_raw,registry_raw,data):
    # Deterministic build day only; browser re-evaluates actual time and exact live record.
    report=screen(base_raw,registry_raw,dt(data["generated_at"]+"T00:00:00Z"))
    fields=("provider","name","record_sha256","applicant_route","public_condition")
    return {"schema_version":1,"routes":[{k:o[k] for k in fields} for o in report["records"] if o["applicant_route"]!="unreviewed_or_changed"]}
def core_snapshot(data,raw):
    r=core_screen(data,raw,dt(data['generated_at']+'T00:00:00Z'))
    hashes={(o['provider'],o['name']):record_hash(o) for o in data['offers']}
    fields=('provider','name','screen','reviewed_on','blocked','unverified','vendor','upstream_source','checks')
    return {'schema_version':1,'reviews':[{**{k:x[k] for k in fields},'record_sha256':hashes[(x['provider'],x['name'])]} for x in r['records'] if x['reviewed_on'] is not None and x['screen']!='expired']}
def update(text,data,applicants=None,protocols=None,script_sha256=None,periods=None,holds_html=None,regions=None,cores=None):
    cards,snapshot=render(data,periods,regions)
    for tag,content in (("offers-start",cards),("snapshot-start",snapshot)):
        end=tag.replace("start","end");pattern=r"(<!-- "+tag+r" -->).*?(<!-- "+end+r" -->)" if tag.startswith("offers") else r'(<script type="application/json" id="snapshot">).*?(</script>)'
        text,n=re.subn(pattern,lambda m:m[1]+"\n"+content+"\n"+m[2],text,count=1,flags=re.S);assert n==1,tag
    if applicants is not None:
        payload=json.dumps(applicants,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        text,n=re.subn(r'(<script type="application/json" id="applicant-snapshot">).*?(</script>)',lambda m:m[1]+"\n"+payload+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if protocols is not None:
        payload=json.dumps(protocols,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        text,n=re.subn(r'(<script type="application/json" id="protocol-snapshot">).*?(</script>)',lambda m:m[1]+"\n"+payload+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if periods is not None:
        payload=json.dumps(periods,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        text,n=re.subn(r'(<script type="application/json" id="period-snapshot">).*?(</script>)',lambda m:m[1]+"\n"+payload+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if regions is not None:
        payload=json.dumps(regions,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        text,n=re.subn(r'(<script type="application/json" id="region-snapshot">).*?(</script>)',lambda m:m[1]+"\n"+payload+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if cores is not None:
        payload=json.dumps(cores,ensure_ascii=False,indent=2).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        text,n=re.subn(r'(<script type="application/json" id="core-snapshot">).*?(</script>)',lambda m:m[1]+"\n"+payload+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if holds_html is not None:
        text,n=re.subn(r'(<!-- holds-start -->).*?(<!-- holds-end -->)',lambda m:m[1]+"\n"+holds_html+"\n"+m[2],text,count=1,flags=re.S);assert n==1
    if script_sha256 is not None:
        if not re.fullmatch("[0-9a-f]{64}",script_sha256):raise ValueError("invalid script digest")
        text,n=re.subn(r'(<script src="offer-status\.js)(?:\?v=[A-Za-z0-9-]+)?("></script>)',lambda m:m[1]+"?v="+script_sha256+m[2],text)
        if n!=1:raise ValueError("exactly one offer-status.js script required")
    text,n=re.subn(r'(<time id="snapshot-date">).*?(</time>)',lambda m:m[1]+esc(data["generated_at"])+m[2],text,count=1);assert n==1
    return text
def main():
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    raw=(root/"offers.json").read_bytes();data=json.loads(raw)
    applicants=applicant_snapshot(raw,(root/"scripts/public-applicant-routes.json").read_bytes(),data)
    protocols=protocol_snapshot(data,(root/"scripts/public-protocols.json").read_bytes())
    periods=period_snapshot(data,(root/"scripts/public-value-periods.json").read_bytes())
    regions=region_snapshot(data,(root/"scripts/public-region-reviews.json").read_bytes())
    cores=core_snapshot(data,(root/"scripts/public-core-reviews.json").read_bytes())
    holds_html=render_holds((root/"scripts/public-candidate-holds.json").read_bytes(),datetime.now(timezone.utc).date(),data)
    index=root/"index.html";old=index.read_text();new=update(old,data,applicants,protocols,hashlib.sha256((root/"offer-status.js").read_bytes()).hexdigest(),periods,holds_html,regions,cores)
    if a.check:
        if new!=old:raise SystemExit("ERROR: static fallback or snapshot drift; run scripts/render_offers.py")
        print("PASS: static fallback, embedded catalogue, applicant, protocol, region and core registries match reviewed sources")
    else:index.write_text(new)
if __name__=="__main__":main()
