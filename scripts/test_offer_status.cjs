"use strict";
const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const api=require("../offer-status.js");
const data=require("./fixtures/offer-status-20261228.json");
const live=require("../offers.json");
const now=Date.parse("2026-12-28T00:00:00Z");
const liveNow=Math.max(now,Date.parse(live.generated_at+"T23:59:59Z"));
const clone=()=>structuredClone(data);
const epic=data.offers.find(o=>o.provider==="Epic Games Store");
const cases=[
 ["actual data valid",()=>{},true],
 ["duplicate",d=>d.offers.push(d.offers[0]),false],
 ["unknown source",d=>d.offers[0].source_type="maybe",false],
 ["invented verification",d=>d.offers[4].source_type="official_terms",false],
 ["future evidence date",d=>d.offers[4].evidence_date="2030-01-01",false],
 ["missing evidence date",d=>d.offers[4].evidence_date=null,false],
 ["no metadata",d=>delete d.offers[0].source_type,false],
 ["invalid exact day",d=>d.offers[5].deadline_at="2027-01-08T16:00:00Z",false],
 ["impossible exact time",d=>d.offers[5].deadline_at="2027-01-07T24:00:00Z",false],
 ["missing deadline source",d=>d.offers[5].deadline_source=null,false],
 ["unexpected deadline source",d=>d.offers[0].deadline_source="https://example.com",false],
 ["source NUL",d=>d.offers[0].evidence_url="https://example.com/\0",false],
 ["source backslash",d=>d.offers[0].evidence_url="https://example.com\\evil",false],
 ["source injection",d=>d.offers[0].evidence_url="javascript:alert(1)",false],
 ["future snapshot",d=>d.generated_at="2030-01-01",false],
 ["older snapshot",d=>d.generated_at="2026-12-18",false],
 ["unknown top field",d=>d.foo=1,false],
 ["empty data",d=>d.offers=[],false],
];
for(const[name,fn,want]of cases)test(name,()=>{const d=clone();fn(d);assert.equal(api.validate(d,now),want);});
test("Epic cutoff exact boundary",()=>{assert.equal(api.effective(epic,Date.parse(epic.deadline_at)-1).status,"verified");assert.equal(api.effective(epic,Date.parse(epic.deadline_at)).status,"dead");});
test("date-only uses end UTC day",()=>{const o={...epic,deadline_at:null,expires_at:"2027-01-07"};assert.equal(api.effective(o,Date.parse("2027-01-07T23:59:59Z")).status,"verified");assert.equal(api.effective(o,Date.parse("2027-01-08T00:00:00Z")).status,"dead");});
test("unknown deadline stays historical",()=>{const o={...epic,deadline_at:null,expires_at:null};assert.equal(api.effective(o,now).status,"verified");assert.match(api.expiryLabel(o),/Unknown/);});
test("dead never revived",()=>assert.equal(api.effective(data.offers[0],0).status,"dead"));
test("filters combine rather than replace",()=>{const o=epic,s=api.effective(o,now);assert.equal(api.matches(o,s,{q:"epic",status:"verified",category:"games",source:"first_hand",expiry:"known"},now),true);assert.equal(api.matches(o,s,{q:"epic",status:"dead"},now),false);});
test("soon excludes dead and includes only known within seven days",()=>{const n=Date.parse("2027-01-07T15:59:00Z");assert.equal(api.matches(epic,api.effective(epic,n),{expiry:"soon"},n),true);assert.equal(api.matches(data.offers[0],api.effective(data.offers[0],n),{expiry:"soon"},n),false);});
test("snapshot embedded byte-equivalent data",()=>{const h=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");const m=h.match(/<script type="application\/json" id="snapshot">([\s\S]*?)<\/script>/);assert.deepEqual(JSON.parse(m[1]),live);assert.equal((h.match(/<article class="offer">/g)||[]).length,live.offers.length);assert.equal((h.match(/Historical record<\/span>/g)||[]).length,live.offers.filter(o=>o.status!=="dead").length);});
class E {
 constructor(tag="div"){this.tag=tag;this.children=[];this.className="";this.textContent="";this.hidden=false;this.value="";this.events={};}
 append(...x){this.children.push(...x);}
 replaceChildren(...x){this.children=x;}
 addEventListener(k,v){this.events[k]=v;}
 setAttribute(k,v){this[k]=v;}
}
function harness(settings={}){
 const ids=Object.fromEntries(["offers","source-status","filters","result-count","snapshot","filter-q","filter-status","filter-source","filter-category","filter-expiry","filter-freshness","filter-value","filter-basis","filter-route","filter-card","filter-sort","reset-filters","shortlist","prepare-shortlist","shortlist-result","shortlist-count","shortlist-text"].map(k=>[k,new E()]));
 if(settings.legacyHTML)for(const k of ["filter-freshness","filter-value","filter-basis","filter-sort","shortlist","prepare-shortlist","shortlist-result","shortlist-count","shortlist-text"])delete ids[k];
 ids.snapshot.textContent=JSON.stringify(settings.initial??data);
 const timers=new Map(),events={};let n=0,t=settings.now??now;
 const doc={getElementById:k=>ids[k],createElement:k=>new E(k),createTextNode:text=>({tag:"#text",textContent:text}),addEventListener:(k,v)=>events[k]=v};
 const win={document:doc,Date:{now:()=>t},setTimeout:(f,n)=>{timers.set(++seq,{f,n});return seq;},clearTimeout:i=>timers.delete(i),addEventListener:(k,v)=>events[k]=v,fetch:async(...args)=>{assert.deepEqual(args,["offers.json",{cache:"no-store",redirect:"error"}]);if(settings.offline)throw Error("offline");return {ok:settings.http!==503,status:settings.http??200,json:async()=>settings.body??clone()};}};
 let seq=0;
 return {win,ids,events,timers,setTime:x=>t=x,visible:()=>ids.offers.children.filter(c=>!c.hidden),badge:c=>c.children[0].children[1].textContent,find:name=>ids.offers.children.find(c=>c.children[0].children[0].textContent.includes(name))};
}
test("DOM mount, filter & clear",async()=>{const h=harness();await api.mount(h.win);assert.equal(h.visible().length,7);assert.match(h.ids["source-status"].textContent,/Fetched/);const q=h.ids["filter-q"];q.value="epic";q.events.input();assert.equal(h.visible().length,1);assert.match(h.badge(h.visible()[0]),/Historical/);h.ids["filter-status"].value="dead";h.ids["filter-status"].events.change();assert.equal(h.visible().length,0);h.ids["reset-filters"].events.click();assert.equal(h.visible().length,7);assert.match(h.ids["result-count"].textContent,/7 of 7/);});
for(const [name,settings] of [["HTTP503",{http:503}],["offline",{offline:true}],["partial",{body:{...clone(),offers:[epic]}}],["dead revival",{body:{...clone(),offers:data.offers.map((o,i)=>i===0?{...o,status:"verified"}:o)}}],["deadline extended",{body:{...clone(),offers:data.offers.map(o=>o===epic?{...o,expires_at:"2027-02-01",deadline_at:"2027-02-01T16:00:00Z"}:o)}}]])test("DOM fallback "+name,async()=>{const h=harness(settings);await api.mount(h.win);assert.equal(h.visible().length,7);assert.match(h.ids["source-status"].textContent,/failed/);});
test("DOM deadline changes after timer and cannot revive on clock rollback",async()=>{const end=Date.parse(epic.deadline_at),h=harness({now:end-1000});await api.mount(h.win);assert.match(h.badge(h.find("Epic")),/Historical/);const [timer]=h.timers.values();assert.equal(timer.n,1000);h.setTime(end);timer.f();assert.match(h.badge(h.find("Epic")),/Expired/);h.setTime(end-1000);h.events.focus();assert.match(h.badge(h.find("Epic")),/Expired/);});
test("DOM text rendering never interprets payload as markup",async()=>{const d=clone();d.offers[0].evidence="<img src=x onerror=alert(1)>";const h=harness({body:d});await api.mount(h.win);assert.ok(h.find("Rainproxy").children.some(n=>n.textContent.includes(d.offers[0].evidence)));});

test("stale evidence uses individual date not snapshot date",()=>{const s=api.effective(epic,now),f=api.freshness(epic,s,now);assert.equal(f.kind,"recheck");assert.equal(f.age,9);});
test("UTC day boundary seven recent or eight recheck",()=>{const o={...epic,evidence_date:"2026-12-21"};assert.equal(api.freshness(o,api.effective(o,now),now).kind,"recent");const later=Date.parse("2026-12-29T00:00:00Z");assert.equal(api.freshness(o,api.effective(o,later),later).kind,"recheck");});
test("dead and expired archive even if recently observed",()=>{const o={...epic,status:"dead",evidence_date:"2026-12-28"};assert.equal(api.freshness(o,api.effective(o,now),now).kind,"archive");const n=Date.parse(epic.deadline_at);assert.equal(api.freshness(epic,api.effective(epic,n),n).kind,"archive");});
test("unknown and future evidence recheck",()=>{for(const date of [null,"2030-01-01","2026-02-30"]){const o={...epic,evidence_date:date};assert.equal(api.freshness(o,api.effective(o,now),now).kind,"recheck");}});
test("fresh official terms clearly not claimed",()=>{const o={...epic,status:"pending",source_type:"official_terms",evidence_date:"2026-12-28"};const f=api.freshness(o,api.effective(o,now),now);assert.equal(f.kind,"recent");assert.match(f.label,/not claimed/);});
test("DOM evidence freshness filter, reset and archive",async()=>{const h=harness();await api.mount(h.win);const f=h.ids["filter-freshness"];f.value="recheck";f.events.change();assert.equal(h.visible().length,3);f.value="archive";f.events.change();assert.equal(h.visible().length,4);f.value="recent";f.events.change();assert.equal(h.visible().length,0);h.ids["reset-filters"].events.click();assert.equal(h.visible().length,7);});
test("cached older HTML with no freshness control still works",async()=>{const h=harness({legacyHTML:true});await api.mount(h.win);assert.equal(h.visible().length,7);h.ids["filter-q"].value="Epic";h.ids["filter-q"].events.input();assert.equal(h.visible().length,1);});
test("new actual snapshot has 4 recent official and 3 recheck",()=>{const counts={recent:0,recheck:0,archive:0};for(const o of require("./fixtures/offer-health-20261228.json").offers)counts[api.freshness(o,api.effective(o,now),now).kind]++;assert.deepEqual(counts,{recent:4,recheck:3,archive:4});});
const valueFixture=require("./fixtures/offer-value-20261228.json");
const valued=name=>valueFixture.offers.find(o=>o.provider===name);
test("value fixture supports old and new records, exact 4 valued",()=>{assert.equal(api.validate(valueFixture,now),true);assert.equal(valueFixture.offers.filter(api.knownValue).length,4);assert.equal(api.validate(data,now),true);});
for(const [name,fn] of [
 ["missing basis",o=>delete o.value_basis],["missing amount",o=>delete o.value_usd],["negative",o=>o.value_usd=-1],
 ["infinite",o=>o.value_usd=Infinity],["boolean",o=>o.value_usd=true],["numeric string",o=>o.value_usd="100"],
 ["unpaired null",o=>o.value_basis=null],["unknown basis",o=>o.value_basis="cash"],["too large",o=>o.value_usd=1e9],
])test("reject value "+name,()=>{const d=structuredClone(valueFixture);fn(d.offers[7]);assert.equal(api.validate(d,now),false);});
test("both value fields null remains unranked",()=>{const d=structuredClone(valueFixture);Object.assign(d.offers[7],{value_usd:null,value_basis:null});assert.ok(api.validate(d,now));assert.equal(api.knownValue(d.offers[7]),false);});
test("value label distinguishes cap vs equivalent vs approval",()=>{assert.match(api.valueLabel(valued("Inference.net")),/Approval-based maximum/);assert.match(api.valueLabel(valued("Keenable")),/Usage equivalent/);assert.match(api.valueLabel(valued("OpenHands")),/subject to approval/);assert.match(api.valueLabel(valued("Devin")),/not a claimed balance/);assert.match(api.valueLabel(epic),/Unranked/);});
test("nominal threshold excludes dead and unknown",()=>{const o=valued("Keenable"),state=api.effective(o,now);assert.ok(api.matches(o,state,{value:"100"},now));assert.ok(!api.matches(o,state,{value:"500"},now));assert.ok(!api.matches(epic,api.effective(epic,now),{value:"100"},now));assert.ok(!api.matches(o,{status:"dead",end:null},{value:"100"},now));assert.ok(!api.matches(o,state,{value:"bogus"},now));});
test("sort value ranks nominal, does not rank dead or unknown",()=>{const sorted=[...valueFixture.offers].sort((a,b)=>api.compareOffers(a,b,"value",now));assert.deepEqual(sorted.slice(0,4).map(o=>o.provider),["Inference.net","Keenable","Devin","OpenHands"]);const dead={...valued("Inference.net"),status:"dead"};assert.ok(api.compareOffers(dead,valued("OpenHands"),"value",now)>0);});
test("DOM actual value filters and sort+reset",async()=>{const h=harness({initial:valueFixture,body:valueFixture});await api.mount(h.win);assert.equal(h.visible().length,11);const min=h.ids["filter-value"],basis=h.ids["filter-basis"],sort=h.ids["filter-sort"];min.value="100";min.events.change();assert.equal(h.visible().length,4);min.value="500";min.events.change();assert.equal(h.visible().length,1);basis.value="price_equivalent";basis.events.change();assert.equal(h.visible().length,0);min.value="100";min.events.change();assert.equal(h.visible().length,1);basis.value="";basis.events.change();sort.value="value";sort.events.change();assert.match(h.visible()[0].children[0].children[0].textContent,/Open-source AI/);h.ids["reset-filters"].events.click();assert.equal(h.visible().length,11);assert.equal(sort.value,"");});
test("legacy HTML with new schema can still search",async()=>{const h=harness({initial:valueFixture,body:valueFixture,legacyHTML:true});await api.mount(h.win);assert.equal(h.visible().length,11);h.ids["filter-q"].value="Inference";h.ids["filter-q"].events.input();assert.equal(h.visible().length,1);});
test("catalogue identity is provider plus campaign, not provider alone",()=>{
 const expected=[["OpenAI","Researcher Access Program","model-api"],["OpenAI","Codex for Open Source maintainer program","coding-agent"],["Inference.net","Open-source AI compute grant","compute"],["Keenable","Monthly search and fetch API allowance","search-api"],["OpenHands","OpenHands and micro1 coding credits","coding-agent"],["Devin","Free with ChatGPT promotion","coding-agent"],["Replit","Holiday two-month Pro offer","coding-agent"]];
 for(const [provider,name,category] of expected){const hits=live.offers.filter(o=>o.provider===provider&&o.name===name);assert.equal(hits.length,1);assert.equal(hits[0].category,category);}
 assert.ok(api.validate(live,liveNow));
});
test("aggregate AI category is filter-only, never valid data",()=>{
 const d=clone();d.offers[0].category="ai-all";assert.equal(api.validate(d,now),false);
});
test("specific AI filters do not confuse unknown, compute, search, or coding",()=>{
 const o=live.offers.find(x=>x.provider==="OpenAI"&&x.name==="Researcher Access Program"),s=api.effective(o,liveNow);
 assert.ok(api.matches(o,s,{category:"model-api",value:"100"},now));
 assert.ok(!api.matches(o,s,{category:"coding-agent",value:"100"},now));
 assert.ok(api.matches(o,s,{category:"ai-all"},now));
 for(const category of ["compute","search-api","coding-agent","ai-credits","voice-api"])assert.ok(!api.matches({...o,category},s,{category:"model-api"},now));
});
test("DOM actual category filter, value intersection and reset",async()=>{
 const h=harness({initial:live,body:live,now:liveNow});await api.mount(h.win);
 const f=h.ids["filter-category"],status=h.ids["filter-status"],min=h.ids["filter-value"];
 f.value="model-api";f.events.change();assert.equal(h.visible().length,live.offers.filter(o=>o.category==="model-api").length);assert.ok(h.visible().some(x=>x.children[0].children[0].textContent.includes("Researcher Access")));
 const expected=(cat,min)=>live.offers.filter(o=>o.category===cat&&api.effective(o,liveNow).status==="pending"&&api.knownValue(o)&&o.value_usd>=min).length;
 status.value="pending";status.events.change();min.value="1000";min.events.change();assert.equal(h.visible().length,expected("model-api",1000));
 f.value="coding-agent";f.events.change();assert.equal(h.visible().length,expected("coding-agent",1000));min.value="100";min.events.change();assert.equal(h.visible().length,expected("coding-agent",100));
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,live.offers.length);
});
test("aggregate AI filter includes voice but unclassified filter does not",()=>{
 const o={...epic,category:"voice-api"};assert.ok(api.matches(o,api.effective(o,now),{category:"ai-all"},now));
 assert.ok(!api.matches(o,api.effective(o,now),{category:"ai-credits"},now));
});
test("claim requirement pair and strict primary-source enums",()=>{
 const o={...epic,claim_route:"signup",card_requirement:"not_required"};
 const d={...clone(),offers:[o]};assert.ok(api.validate(d,now));
 for(const mutate of [x=>delete x.claim_route,x=>delete x.card_requirement,x=>x.card_requirement="never",x=>x.card_requirement=["not_required"],x=>x.claim_route=["signup"],x=>x.claim_route=null,x=>{x.source_type="unverified";x.status="pending";}]){const q=structuredClone(d);mutate(q.offers[0]);assert.ok(!api.validate(q,now));}
});
test("no-card filter never treats unknown or dead as no-card",()=>{
 const o={...epic,claim_route:"signup",card_requirement:"not_required"};const s=api.effective(o,now);
 assert.ok(api.matches(o,s,{route:"signup",card:"not_required"},now));
 assert.ok(!api.matches(o,s,{route:"business_email",card:"not_required"},now));
 for(const card of ["required","unknown","conditional",undefined])assert.ok(!api.matches({...o,card_requirement:card},s,{card:"not_required"},now));
 assert.ok(!api.matches(o,{...s,status:"dead"},{card:"not_required"},now));
 assert.ok(!api.matches(o,{...s,status:"dead"},{route:"signup"},now));
 assert.ok(api.matches(epic,s,{card:"unknown"},now));
 assert.match(api.claimLabel(o),/eligibility not established/);
});
test("DOM real claim filters intersect with practical type and amount",async()=>{
 const h=harness({initial:live,body:live,now:liveNow});await api.mount(h.win);
 const card=h.ids["filter-card"],route=h.ids["filter-route"],cat=h.ids["filter-category"],min=h.ids["filter-value"];
 card.value="not_required";card.events.change();min.value="100";min.events.change();
 const expected=live.offers.filter(o=>api.effective(o,liveNow).status!=="dead"&&o.card_requirement==="not_required"&&o.value_usd>=100);
 assert.equal(h.visible().length,expected.length);
 cat.value="search-api";cat.events.change();route.value="account_verification";route.events.change();
 assert.equal(h.visible().length,expected.filter(o=>o.category==="search-api"&&o.claim_route==="account_verification").length);
 assert.ok(h.visible().every(x=>x.children.some(t=>t.textContent.includes("Signup + verification"))));
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,live.offers.length);assert.equal(card.value,"");
});
test("shortlist includes only reviewed recent public pending >=100",()=>{
 const o=valued("Keenable"),sentinel="PRIVATE-FIXTURE-DO-NOT-EXPORT";
 const cases=[o,{...o,name:"private",source_access:"private_record",notes:sentinel},{...o,name:"login",source_access:"login_required",notes:sentinel},{...o,name:"firsthand",source_type:"first_hand",status:"verified",notes:sentinel},{...o,name:"dead",status:"dead",notes:sentinel},{...o,name:"stale",evidence_date:"2026-12-20",notes:sentinel},{...o,name:"small",value_usd:99,notes:sentinel},{...o,name:"expired",expires_at:"2026-12-27",notes:sentinel},{...o,name:"unverified",source_type:"unverified",notes:sentinel},{...o,name:"bad-link",evidence_url:"javascript:alert(1)",notes:sentinel}];
 const r=api.publicShortlist(cases,{},now);
 assert.equal(r.count,1);assert.match(r.text,/Keenable/);assert.match(r.text,/not been claimed/);assert.match(r.text,/https:\/\/docs\.keenable\.ai\/credits/);assert.ok(!r.text.includes(sentinel));
});
test("shortlist honours category, value, route, card, and actual cutoff",()=>{
 const o=live.offers.find(o=>o.provider==="Replit"),end=Date.parse(o.deadline_at);
 const r=api.publicShortlist([o],{category:"coding-agent",value:"100",route:"business_email",card:"not_required"},end-1);
 assert.equal(r.count,1);assert.match(r.text,/2027-01-01 07:59:00 UTC/);
 assert.equal(api.publicShortlist([o],{},end).count,0);
 for(const f of [{category:"model-api"},{value:"500"},{card:"unknown"},{route:"signup"}])assert.equal(api.publicShortlist([o],f,end-1).count,0);
});
test("shortlist cannot imply current check when browser used fallback",()=>{
 const o=valued("Keenable");const r=api.publicShortlist([o],{},now,"historical snapshot (fetch failed)");
 assert.match(r.text,/fetch failed/);assert.match(r.text,/account not verified/);
 for(const t of [NaN,Infinity,1e20])assert.equal(api.publicShortlist([o],{},t).count,0);
});
test("shortlist respects sort and source evidence fields",()=>{
 const a={...valued("Inference.net"),notes:"One\nTwo"},b=valued("Keenable");
 const r=api.publicShortlist([b,a],{sort:"value"},now);
 assert.equal(r.count,2);assert.ok(r.text.indexOf("1. Inference.net")<r.text.indexOf("2. Keenable"));
 assert.match(r.text,/Conditions: One Two/);assert.match(r.text,/Evidence date: 2026-12-28/);
});
test("DOM filtered public shortlist updates, hides, and clears when no match",async()=>{
 const h=harness({initial:live,body:live,now:liveNow});await api.mount(h.win);
 const show=h.ids["prepare-shortlist"],area=h.ids["shortlist-text"],result=h.ids["shortlist-result"],cat=h.ids["filter-category"],card=h.ids["filter-card"];
 assert.equal(result.hidden,true);show.events.click();assert.equal(result.hidden,false);assert.match(area.value,/fetched public catalogue/);
 assert.ok(!area.value.includes("Rainproxy"));assert.ok(!area.value.includes("account details intentionally"));
 cat.value="search-api";cat.events.change();card.value="not_required";card.events.change();assert.equal(h.ids["shortlist-count"].textContent,api.publicShortlist(live.offers,{category:"search-api",card:"not_required"},liveNow).count+" public shortlist record(s) · not claimed.");
 assert.match(area.value,/Keenable/);assert.match(area.value,/You.com/);assert.match(area.value,/Parallel/);assert.ok(!/^\d+\. Exa —/m.test(area.value));
 h.ids["filter-status"].value="dead";h.ids["filter-status"].events.change();assert.match(h.ids["shortlist-count"].textContent,/0 public shortlist/);assert.ok(!area.value.includes("Keenable"));
 show.events.click();assert.equal(result.hidden,true);
});
test("DOM fallback accurately marks shortlist provenance",async()=>{
 const h=harness({initial:valueFixture,offline:true});await api.mount(h.win);h.ids["prepare-shortlist"].events.click();
 assert.match(h.ids["shortlist-text"].value,/fetch or validation failed/);assert.match(h.ids["shortlist-count"].textContent,/4 public shortlist/);
});
test("typical award reference is not a fixed credit, cap or entitlement",()=>{
 const o=live.offers.find(x=>x.provider==="Modal"&&x.name==="Modal for Builders individual project grant");
 assert.ok(o);assert.equal(o.value_basis,"typical_lower_reference");assert.equal(o.value_usd,1000);
 assert.match(api.valueLabel(o),/Typical award lower reference/);assert.match(o.amount,/may be lower or higher/);
 assert.ok(api.matches(o,api.effective(o,liveNow),{basis:"typical_lower_reference",value:"1000"},liveNow));
 assert.ok(!api.matches(o,api.effective(o,liveNow),{basis:"direct_credit"},liveNow));
 assert.ok(!api.matches(o,api.effective(o,liveNow),{basis:"reviewed_maximum"},liveNow));
 assert.match(api.publicShortlist([o],{},liveNow).text,/Typical award lower reference/);
});
test("actual known card requirement is excluded from no-card shortlist",()=>{
 const o=live.offers.find(x=>x.provider==="Lambda");assert.equal(o.card_requirement,"required");
 assert.match(o.notes,/\$10 refundable preauthorization/);
 assert.equal(api.publicShortlist([o],{card:"not_required"},liveNow).count,0);
 assert.equal(api.publicShortlist([o],{card:"required"},liveNow).count,1);
});
