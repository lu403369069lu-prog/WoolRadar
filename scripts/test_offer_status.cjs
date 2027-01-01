"use strict";
const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const api=require("../offer-status.js");
const data=require("./fixtures/offer-status-20261228.json");
const live=require("../offers.json");
// Frozen pre-expiry catalogue scenarios; nonpublic evidence replaced by placeholders.
const historic=require("./fixtures/catalogue-pre-replit-expiry-20261228.json");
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
 replaceChild(node,prev){const i=this.children.indexOf(prev);assert.ok(i>=0);this.children[i]=node;}
 addEventListener(k,v){this.events[k]=v;}
 setAttribute(k,v){this[k]=v;}
}
function harness(settings={}){
 const ids=Object.fromEntries(["offers","source-status","filters","result-count","preset-status","snapshot","applicant-snapshot","protocol-snapshot","filter-q","filter-status","filter-source","filter-access","filter-category","filter-expiry","filter-freshness","filter-value","filter-basis","filter-route","filter-card","filter-applicant","filter-protocol","filter-sort","reset-filters","compact-toggle","compact-status","shortlist","prepare-shortlist","shortlist-result","shortlist-count","shortlist-text"].map(k=>[k,new E()]));
 if(settings.cores!==undefined&&!settings.legacyHTML){ids["core-snapshot"]=new E();ids["core-snapshot"].textContent=JSON.stringify(settings.cores);ids["filter-core"]=new E();ids["core-summary"]=new E();}
 if(settings.regions!==undefined&&!settings.legacyHTML){ids["region-snapshot"]=new E();ids["region-snapshot"].textContent=JSON.stringify(settings.regions);ids["filter-region"]=new E();}
 if(settings.legacyHTML)for(const k of ["protocol-snapshot","filter-protocol","applicant-snapshot","filter-applicant","filter-access","filter-freshness","filter-value","filter-basis","filter-sort","compact-toggle","compact-status","shortlist","prepare-shortlist","shortlist-result","shortlist-count","shortlist-text"])delete ids[k];
 if(!settings.legacyHTML)for(const k of ["core-candidate","core-unverified","core-excluded","personal-no-card","individual-project","independent-research","oss","bootstrapped","model-api","codex-docs","responses-docs","sharing-required","soon"])ids["view-count-"+k]=new E("span");
 ids.snapshot.textContent=JSON.stringify(settings.initial??data);
 if(ids["protocol-snapshot"])ids["protocol-snapshot"].textContent=JSON.stringify(settings.protocols??{});
 if(ids["applicant-snapshot"])ids["applicant-snapshot"].textContent=JSON.stringify(settings.applicants??{});
 const timers=new Map(),events={};let n=0,t=settings.now??now;
 const doc={getElementById:k=>ids[k],createElement:k=>new E(k),createTextNode:text=>({tag:"#text",textContent:text}),addEventListener:(k,v)=>events[k]=v};
 const win={document:doc,Date:{now:()=>t},setTimeout:(f,n)=>{timers.set(++seq,{f,n});return seq;},clearTimeout:i=>timers.delete(i),addEventListener:(k,v)=>events[k]=v,fetch:async(...args)=>{assert.deepEqual(args,["offers.json",{cache:"no-store",redirect:"error"}]);if(settings.offline)throw Error("offline");return {ok:settings.http!==503,status:settings.http??200,json:async()=>settings.body??clone()};}};
 let seq=0,lastUrl=null;
 if(settings.search!==undefined){
  win.location={search:settings.search,href:"https://example.com/WoolRadar/"+settings.search};
  win.history={replaceState:(state,title,url)=>{lastUrl=url;}};
 }
 return {win,ids,events,timers,lastUrl:()=>lastUrl,setTime:x=>t=x,visible:()=>ids.offers.children.filter(c=>!c.hidden),badge:c=>c.children[0].children[1].textContent,find:name=>ids.offers.children.find(c=>c.children[0].children[0].textContent.includes(name))};
}
test("DOM mount, filter & clear",async()=>{const h=harness();await api.mount(h.win);assert.equal(h.visible().length,7);assert.match(h.ids["source-status"].textContent,/Fetched/);const q=h.ids["filter-q"];q.value="epic";q.events.input();assert.equal(h.visible().length,1);assert.match(h.badge(h.visible()[0]),/Historical/);h.ids["filter-status"].value="dead";h.ids["filter-status"].events.change();assert.equal(h.visible().length,0);h.ids["reset-filters"].events.click();assert.equal(h.visible().length,7);assert.match(h.ids["result-count"].textContent,/7 of 7/);});
for(const [name,settings] of [["HTTP503",{http:503}],["offline",{offline:true}],["partial",{body:{...clone(),offers:[epic]}}],["dead revival",{body:{...clone(),offers:data.offers.map((o,i)=>i===0?{...o,status:"verified"}:o)}}],["deadline extended",{body:{...clone(),offers:data.offers.map(o=>o===epic?{...o,expires_at:"2027-02-01",deadline_at:"2027-02-01T16:00:00Z"}:o)}}]])test("DOM fallback "+name,async()=>{const h=harness(settings);await api.mount(h.win);assert.equal(h.visible().length,7);assert.match(h.ids["source-status"].textContent,/failed/);});
test("DOM deadline changes after timer and cannot revive on clock rollback",async()=>{const end=Date.parse(epic.deadline_at),h=harness({now:end-1000});await api.mount(h.win);assert.match(h.badge(h.find("Epic")),/Historical/);const [timer]=h.timers.values();assert.equal(timer.n,1000);h.setTime(end);timer.f();assert.match(h.badge(h.find("Epic")),/Expired/);h.setTime(end-1000);h.events.focus();assert.match(h.badge(h.find("Epic")),/Expired/);});
test("DOM text rendering never interprets payload as markup",async()=>{const d=clone();d.offers[0].evidence="<img src=x onerror=alert(1)>";const h=harness({body:d});await api.mount(h.win);assert.ok(h.find("Rainproxy").children.find(n=>n.tag==="details").children.some(n=>n.textContent.includes(d.offers[0].evidence)));});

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
test("legacy HTML with new schema can still search",async()=>{const h=harness({initial:valueFixture,body:valueFixture,legacyHTML:true});await api.mount(h.win);assert.equal(h.visible().length,11);h.ids["filter-q"].value="Inference";h.ids["filter-q"].events.input();assert.equal(h.visible().length,3);h.ids["filter-q"].value="Inference.net";h.ids["filter-q"].events.input();assert.equal(h.visible().length,1);});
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
 const o=historic.offers.find(o=>o.provider==="Replit"),end=Date.parse(o.deadline_at);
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

const html=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
const liveApplicantSnapshot=JSON.parse(html.match(/<script type="application\/json" id="applicant-snapshot">([\s\S]*?)<\/script>/)[1]);
const routeRegistry=require("./public-applicant-routes.json");
const applicantFixture=require("./fixtures/applicant-route-20261228.json");
const applicantData=applicantFixture.catalogue,applicantSnapshot=applicantFixture.snapshot;
const applicantMap=api.applicantIndex(applicantSnapshot,applicantData.offers);
const applicantNow=Date.parse("2026-12-28T04:13:00Z");
const person=o=>api.matches(o,api.effective(o,applicantNow),{applicant:"personal",value:"100"},applicantNow,applicantMap);
function applicantNamed(provider,name){return applicantData.offers.find(x=>x.provider===provider&&(!name||x.name===name));}
test("embedded current applicant routes derived from reviewed public registry only",()=>{
 const index=api.applicantIndex(liveApplicantSnapshot,live.offers);
 assert.equal(liveApplicantSnapshot.schema_version,1);
 assert.equal(liveApplicantSnapshot.routes.length,index.size);
 for(const r of liveApplicantSnapshot.routes){
  assert.ok(routeRegistry.routes.some(x=>Object.keys(x).every(k=>x[k]===r[k])));
  const o=live.offers.find(x=>x.provider===r.provider&&x.name===r.name);
  assert.equal(o.source_type,"official_terms");assert.equal(o.source_access,"public_source");assert.equal(o.status,"pending");
 }
 assert.ok(!JSON.stringify(liveApplicantSnapshot).includes("apikey.casa"));
});
test("personal route includes only reviewed current ordinary or explicitly independent paths",()=>{
 const p=applicantData.offers.filter(person);
 for(const name of ["Keenable","You.com","Deepgram","Modal","CloudRift","Yotta Labs","Lambda","Open Intelligence Foundation (CRS initiative)","Akamai Cloud"])
  assert.ok(p.some(o=>o.provider===name),name);
 for(const name of ["GPU MODE","Ona","Replit","Devin","OpenRouter","Thinking Machines Lab","Sail Research","Epochal","Firecrawl"])
  assert.ok(!p.some(o=>o.provider===name),name);
 assert.equal(api.applicantInfo(applicantNamed("Lambda"),applicantNow,applicantMap).route,"independent_research_explicit");
 assert.ok(!api.matches(applicantNamed("Lambda"),api.effective(applicantNamed("Lambda"),applicantNow),{applicant:"personal",card:"not_required"},applicantNow,applicantMap));
});
test("changed note or value invalidates classification despite same name",()=>{
 const o=applicantNamed("Modal");
 for(const changed of [{...o,notes:o.notes+" changed"},{...o,value_usd:o.value_usd+1},{...o,evidence_date:"2026-12-27"},{...o,provider:o.provider.toUpperCase()}]){
  assert.equal(api.applicantInfo(changed,applicantNow,applicantMap).route,"unreviewed_or_changed");
  assert.ok(!person(changed));
 }
 const reorder=Object.fromEntries(Object.entries(o).reverse());assert.ok(person(reorder));
});
test("known expiry, age, private and under-threshold never enter applicant screen",()=>{
 const o=applicantNamed("Modal");
 for(const changed of [{...o,status:"dead"},{...o,source_access:"private_record"},{...o,source_type:"first_hand"},{...o,value_usd:99}])assert.equal(api.applicantInfo(changed,applicantNow,applicantMap),null);
 assert.equal(api.applicantInfo(o,Date.parse("2027-01-05T00:00:00Z"),applicantMap),null);
 const fixed=applicantNamed("Replit");assert.equal(api.applicantInfo(fixed,Date.parse(fixed.deadline_at),applicantMap),null);
});
test("corrupt registry fails closed",()=>{
 for(const bad of [null,{}, {...applicantSnapshot,schema_version:2},{...applicantSnapshot,routes:[applicantSnapshot.routes[0],applicantSnapshot.routes[0]]},{...applicantSnapshot,routes:[{...applicantSnapshot.routes[0],applicant_route:"guaranteed"}]},{...applicantSnapshot,routes:[{...applicantSnapshot.routes[0],record_sha256:"abc"}]}]){
  const m=api.applicantIndex(bad,applicantData.offers);assert.equal(m.size,0);
  assert.equal(api.applicantInfo(applicantNamed("Modal"),applicantNow,m).route,"unreviewed_or_changed");
 }
});
test("private baseline route cannot enter index",()=>{
 const privateOffer=applicantData.offers.find(o=>o.source_access==="private_record");
 const r={...applicantSnapshot.routes[0],provider:privateOffer.provider,name:privateOffer.name};
 assert.equal(api.applicantIndex({schema_version:1,routes:[r]},applicantData.offers).size,0);
});
test("applicant shortlist uses reviewed route and no private data",()=>{
 const r=api.publicShortlist(applicantData.offers,{applicant:"personal",value:"100"},applicantNow,"catalogue",applicantMap);
 assert.equal(r.count,applicantData.offers.filter(person).length);assert.match(r.text,/Applicant: Explicit independent project/);assert.match(r.text,/individual eligibility not established/);
 assert.ok(!r.text.includes("GPU MODE"));assert.ok(!r.text.includes("SYNTHETIC_PRIVATE_SENTINEL"));
});
test("DOM applicant group intersects no-card and reset",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow,applicants:applicantSnapshot});await api.mount(h.win);
 const f=h.ids["filter-applicant"],card=h.ids["filter-card"],min=h.ids["filter-value"];
 f.value="personal";f.events.change();min.value="100";min.events.change();assert.equal(h.visible().length,applicantData.offers.filter(person).length);
 card.value="not_required";card.events.change();assert.equal(h.visible().length,applicantData.offers.filter(o=>person(o)&&o.card_requirement==="not_required").length);
 h.ids["prepare-shortlist"].events.click();assert.equal(h.ids["shortlist-count"].textContent,h.visible().length+" public shortlist record(s) · not claimed.");
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,applicantData.offers.length);assert.equal(f.value,"");
});
test("DOM live changed record cannot use embedded reviewed route",async()=>{
 const altered=structuredClone(applicantData),o=altered.offers.find(x=>x.provider==="Modal");o.notes+=" Changed live terms.";
 const h=harness({initial:applicantData,body:altered,now:applicantNow,applicants:applicantSnapshot});await api.mount(h.win);
 h.ids["filter-applicant"].value="personal";h.ids["filter-applicant"].events.change();assert.ok(!h.visible().includes(h.find("Modal for Builders")));
 h.ids["filter-applicant"].value="unreviewed_or_changed";h.ids["filter-applicant"].events.change();assert.ok(h.visible().includes(h.find("Modal for Builders")));
});
test("DOM absent old registry does not prevent ordinary filter and no personal match",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow});await api.mount(h.win);
 assert.equal(h.visible().length,applicantData.offers.length);h.ids["filter-applicant"].value="personal";h.ids["filter-applicant"].events.change();assert.equal(h.visible().length,0);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,applicantData.offers.length);
});

test("new ambassador route excludes ordinary personal filter and retains distinct activity",()=>{
 const o=applicantNamed("Firecrawl"),s=api.effective(o,applicantNow);
 assert.equal(api.applicantInfo(o,applicantNow,applicantMap).route,"ambassador_activity_required");
 assert.ok(api.matches(o,s,{applicant:"ambassador_activity_required",value:"100"},applicantNow,applicantMap));
 assert.ok(!person(o));
 assert.match(api.applicantLabel(o,applicantNow,applicantMap),/activity required/);
});
test("Akamai signup route still enforces required card when combining filters",()=>{
 const o=applicantNamed("Akamai Cloud"),s=api.effective(o,applicantNow);
 assert.ok(person(o));
 assert.ok(api.matches(o,s,{applicant:"personal",card:"required"},applicantNow,applicantMap));
 assert.ok(!api.matches(o,s,{applicant:"personal",card:"not_required"},applicantNow,applicantMap));
});
test("Epochal maintainer proof separate from personal account",()=>{
 const o=applicantNamed("Epochal"),s=api.effective(o,applicantNow);
 assert.ok(api.matches(o,s,{applicant:"open_source_maintainer_or_project",value:"100"},applicantNow,applicantMap));
 assert.ok(!person(o));
});

const sharingFixture=require("./fixtures/applicant-sharing-20261228.json");
const sharingData=sharingFixture.catalogue,sharingMap=api.applicantIndex(sharingFixture.snapshot,sharingData.offers);
const sharingAt=Date.parse("2026-12-28T04:28:00Z");
test("training data sharing prerequisite explicitly separate from ordinary applicant",()=>{
 assert.equal(sharingMap.size,2);
 for(const o of sharingData.offers){
  assert.equal(api.applicantInfo(o,sharingAt,sharingMap).route,"data_sharing_required");
  assert.match(api.applicantLabel(o,sharingAt,sharingMap),/Training data sharing required/);
  assert.ok(!api.matches(o,api.effective(o,sharingAt),{applicant:"personal"},sharingAt,sharingMap));
 }
});
test("OpenAI complimentary tokens require eligible existing account opt-in, not signup or no card",()=>{
 const o=sharingData.offers.find(x=>x.provider==="OpenAI"),s=api.effective(o,sharingAt);
 assert.ok(api.validate(sharingData,sharingAt));
 assert.ok(api.matches(o,s,{route:"eligible_account_opt_in",applicant:"data_sharing_required"},sharingAt,sharingMap));
 assert.ok(!api.matches(o,s,{route:"signup"},sharingAt,sharingMap));
 assert.ok(!api.matches(o,s,{card:"not_required"},sharingAt,sharingMap));
 assert.equal(o.value_usd,300);assert.equal(o.value_basis,"price_equivalent");
 assert.match(o.notes,/Build same scenario \$75/);assert.match(o.notes,/positive balance/);assert.match(o.notes,/never sensitive/);
});
test("sharing offers are not included by personal shortcut or no-card filter",()=>{
 const r=api.publicShortlist(sharingData.offers,{applicant:"data_sharing_required"},sharingAt,"fixture",sharingMap);
 assert.equal(r.count,2);assert.match(r.text,/Training data sharing required/);assert.match(r.text,/private engineering data/);
 assert.equal(api.publicShortlist(sharingData.offers,{applicant:"personal"},sharingAt,"fixture",sharingMap).count,0);
 assert.equal(api.publicShortlist(sharingData.offers,{applicant:"data_sharing_required",card:"not_required"},sharingAt,"fixture",sharingMap).count,0);
});

test("known fixed preset returns only allowlisted filter state",()=>{
 const p=api.presetFromSearch("?view=personal-no-card&q=private-phrase&rev=123");
 assert.deepEqual(p.filters,{status:"pending",source:"official_terms",access:"public_source",freshness:"recent",value:"100",applicant:"personal",card:"not_required"});
 assert.ok(!JSON.stringify(p).includes("private-phrase"));
 for(const id of ["individual-project","independent-research","oss","bootstrapped","model-api","codex-docs","responses-docs","sharing-required","soon"]){
  const x=api.presetFromSearch("?view="+id);
  assert.equal(x.id,id);assert.equal(x.filters.status,"pending");assert.equal(x.filters.value,"100");
 }
});
test("unknown, duplicate, malicious and missing view never apply",()=>{
 for(const s of [undefined,"","?view=unknown","?view=personal-no-card&view=oss","?view=__proto__","?view=constructor","?view=%3Cscript%3E","?applicant=personal&card=not_required"]){
  assert.equal(api.presetFromSearch(s),null);
 }
});
test("DOM direct personal no-card preset shows only ordinary verified-terms candidates",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow,applicants:applicantSnapshot,search:"?view=personal-no-card&rev=abc"});
 await api.mount(h.win);
 assert.equal(h.ids["filter-personal"],undefined);
 assert.equal(h.ids["filter-applicant"].value,"personal");assert.equal(h.ids["filter-card"].value,"not_required");
 assert.equal(h.visible().length,3);
 assert.match(h.ids["preset-status"].textContent,/Quick view loaded/);
 h.ids["prepare-shortlist"].events.click();assert.equal(h.ids["shortlist-count"].textContent,"3 public shortlist record(s) · not claimed.");
 h.ids["reset-filters"].events.click();
 assert.equal(h.visible().length,applicantData.offers.length);assert.equal(h.ids["preset-status"].textContent,"");assert.equal(h.lastUrl(),"/WoolRadar/?rev=abc");
});
test("DOM preset does not partially apply in old HTML",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow,applicants:applicantSnapshot,search:"?view=personal-no-card",legacyHTML:true});
 await api.mount(h.win);
 assert.equal(h.visible().length,applicantData.offers.length);assert.equal(h.ids["filter-card"].value,"");assert.equal(h.ids["filter-status"].value,"");
});
test("DOM sharing preset keeps explicit commitment and does not infer no card",async()=>{
 const h=harness({initial:sharingData,body:sharingData,now:sharingAt,applicants:sharingFixture.snapshot,search:"?view=sharing-required"});
 await api.mount(h.win);
 assert.equal(h.visible().length,2);assert.equal(h.ids["filter-applicant"].value,"data_sharing_required");assert.equal(h.ids["filter-card"].value,"");
 h.ids["filter-card"].value="not_required";h.ids["filter-card"].events.change();assert.equal(h.visible().length,0);
});
test("fixed quick links cannot carry user search text",()=>{
 const h=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const links=[...h.matchAll(/href="\?view=([^"]+)"/g)].map(m=>m[1]);
 assert.deepEqual(links,["core-candidate","core-unverified","core-excluded","personal-no-card","individual-project","independent-research","oss","bootstrapped","model-api","codex-docs","responses-docs","sharing-required","soon"]);
 assert.ok(links.every(x=>api.presetFromSearch("?view="+x)));
});

test("model API preset excludes valued login-gated official terms, unlike unfiltered history",()=>{
 const o=applicantData.offers.find(x=>x.category==="model-api"&&x.status==="pending");
 const gated={...o,source_access:"login_required"},s=api.effective(gated,applicantNow);
 assert.ok(api.matches(gated,s,{},applicantNow,applicantMap));
 assert.ok(!api.matches(gated,s,api.presetFromSearch("?view=model-api").filters,applicantNow,applicantMap));
 const d=structuredClone(applicantData),target=d.offers.find(x=>x.provider===o.provider&&x.name===o.name);target.source_access="login_required";
 return (async()=>{const h=harness({initial:d,body:d,now:applicantNow,applicants:applicantSnapshot,search:"?view=model-api"});await api.mount(h.win);
 assert.equal(h.ids["filter-access"].value,"public_source");assert.ok(!h.visible().includes(h.find(o.name)));})();
});

test("preset with absent select option does not partially apply",async()=>{
 const h=harness({initial:sharingData,body:sharingData,now:sharingAt,applicants:sharingFixture.snapshot,search:"?view=sharing-required"});
 h.ids["filter-applicant"].options=[{value:""},{value:"personal"}];
 await api.mount(h.win);
 assert.equal(h.ids["filter-status"].value,"");assert.equal(h.ids["filter-value"].value,"");assert.equal(h.visible().length,2);
});

const devinPacket=require("../docs/DOT-20261228-022-intake.json");
const devinReview=require("../docs/DOT-20261228-022-applicant-review.json");
const devinData={...sharingData,offers:devinPacket.candidates.map(c=>({...c.offer,value_usd:c.value_usd,value_basis:c.value_basis}))};
const devinSnapshot={schema_version:1,routes:devinReview.reviews.map(({provider,name,record_sha256,applicant_route,public_condition})=>({provider,name,record_sha256,applicant_route,public_condition}))};
const devinIndex=api.applicantIndex(devinSnapshot,devinData.offers);
test("two distinct Devin program records remain separate from prior subscription campaign",()=>{
 assert.ok(api.validate(devinData,sharingAt));assert.equal(devinIndex.size,2);
 const oss=devinData.offers.find(o=>o.name.startsWith("Open Source")),game=devinData.offers.find(o=>o.name.startsWith("Indie game"));
 assert.equal(oss.value_usd,500);assert.equal(game.value_usd,1337);assert.notEqual(oss.name,game.name);
 assert.equal(api.applicantInfo(oss,sharingAt,devinIndex).route,"open_source_maintainer_or_project");
 assert.equal(api.applicantInfo(game,sharingAt,devinIndex).route,"specialized_project_required");
});
test("specialized gaming route not ordinary independent or no-card, contest not counted",()=>{
 const game=devinData.offers.find(o=>o.name.startsWith("Indie game")),s=api.effective(game,sharingAt);
 assert.ok(api.matches(game,s,{applicant:"specialized_project_required",value:"100"},sharingAt,devinIndex));
 assert.ok(!api.matches(game,s,{applicant:"personal"},sharingAt,devinIndex));
 assert.ok(!api.matches(game,s,{card:"not_required"},sharingAt,devinIndex));
 assert.match(game.notes,/weekly public clip contest separately judged/);assert.equal(game.value_usd,1337);
});
test("Devin OSS under-fork threshold consideration not guaranteed",()=>{
 const oss=devinData.offers.find(o=>o.name.startsWith("Open Source"));
 assert.match(oss.notes,/smaller repos considered, no guaranteed approval/);
 const r=api.publicShortlist(devinData.offers,{applicant:"open_source_maintainer_or_project"},sharingAt,"fixture",devinIndex);
 assert.equal(r.count,1);assert.match(r.text,/\$500/);assert.ok(!r.text.includes("Indie game"));
});

const bootTerms=require("../docs/DOT-20261228-024-terms-receipt.json");
const bootReview=require("../docs/DOT-20261228-024-applicant-review.json");
const bootData={...sharingData,offers:bootTerms.events.map(e=>e.after)};
const bootSnapshot={schema_version:1,routes:bootReview.reviews.map(({provider,name,record_sha256,applicant_route,public_condition})=>({provider,name,record_sha256,applicant_route,public_condition}))};
const bootIndex=api.applicantIndex(bootSnapshot,bootData.offers);
test("self-funded product route requires review and never joins ordinary personal route",()=>{
 const t=Date.parse("2026-12-28T05:00:00Z");assert.ok(api.validate(bootData,t));assert.equal(bootIndex.size,2);
 for(const o of bootData.offers){
  const s=api.effective(o,t);
  assert.ok(api.matches(o,s,api.presetFromSearch("?view=bootstrapped").filters,t,bootIndex));
  assert.ok(!api.matches(o,s,{applicant:"personal"},t,bootIndex));
  assert.equal(api.applicantInfo({...o,notes:o.notes+" Changed."},t,bootIndex).route,"unreviewed_or_changed");
 }
 const r=api.publicShortlist(bootData.offers,{applicant:"bootstrapped_product_review",card:"not_required"},t,"fixture",bootIndex);
 assert.equal(r.count,1);assert.match(r.text,/Massive/);assert.ok(!r.text.includes("Sail Research"));
});
test("direct self-funded shortcut and export preserve applicant constraints",async()=>{
 const h=harness({initial:bootData,body:bootData,now:Date.parse("2026-12-28T05:00:00Z"),applicants:bootSnapshot,search:"?view=bootstrapped"});
 await api.mount(h.win);
 assert.equal(h.visible().length,2);assert.equal(h.ids["filter-applicant"].value,"bootstrapped_product_review");
 h.ids["prepare-shortlist"].events.click();
 assert.equal(h.ids["shortlist-count"].textContent,"2 public shortlist record(s) · not claimed.");
 h.ids["filter-card"].value="not_required";h.ids["filter-card"].events.change();assert.equal(h.visible().length,1);
});

const protoFix=require("./fixtures/protocol-20261228.json"),protoData=protoFix.data,protoSnap=protoFix.registry;
const protoMap=api.protocolIndex(protoSnap,protoData.offers),protoAt=Date.parse("2026-12-28T05:00:00Z");
test("protocol selection distinct from model category and from account/claim",()=>{
 assert.equal(protoMap.size,7);
 const picked=protoData.offers.filter(o=>api.matches(o,api.effective(o,protoAt),api.presetFromSearch("?view=codex-docs").filters,protoAt,null,protoMap));
 assert.deepEqual(picked.map(o=>o.provider).sort(),["Inference.net","OpenRouter","Requesty"]);
 const all=protoData.offers.filter(o=>api.matches(o,api.effective(o,protoAt),api.presetFromSearch("?view=responses-docs").filters,protoAt,null,protoMap));
 assert.equal(all.length,7);assert.ok(picked.some(o=>o.category==="compute"));
 for(const o of picked){assert.match(api.protocolLabel(api.protocolInfo(o,protoAt,protoMap)),/no runtime or account test/);}
});
test("protocol metadata stale future or changed record fails closed",()=>{
 const o=protoData.offers[0];
 assert.equal(api.protocolInfo({...o,notes:o.notes+" updated"},protoAt,protoMap),null);
 assert.equal(api.protocolInfo(o,Date.parse("2027-01-05T00:00:00Z"),protoMap),null);
 assert.equal(api.protocolInfo(o,Date.parse("2026-12-27T23:59:59Z"),protoMap),null);
 for(const bad of ["https://example.com/x","javascript:alert(1)","https://docs.inference.net@evil.example/"]){
  const s=structuredClone(protoSnap);s.protocols[0].source_url=bad;assert.equal(api.protocolIndex(s,protoData.offers).size,0);
 }
});
test("protocol duplicate and private pin rejected",()=>{
 const s=structuredClone(protoSnap);s.protocols.push(s.protocols[0]);assert.equal(api.protocolIndex(s,protoData.offers).size,0);
 const d=structuredClone(protoData);d.offers[0].source_access="private_record";assert.equal(api.protocolIndex(protoSnap,d.offers).size,0);
});
test("real-page protocol guide shortcut and public export include docs only",async()=>{
 const h=harness({initial:protoData,body:protoData,now:protoAt,protocols:protoSnap,search:"?view=codex-docs"});
 await api.mount(h.win);assert.equal(h.visible().length,3);assert.equal(h.ids["filter-protocol"].value,"codex_guide");
 h.ids["prepare-shortlist"].events.click();const txt=h.ids["shortlist-text"].value;
 assert.equal(h.ids["shortlist-count"].textContent,"3 public shortlist record(s) · not claimed.");
 assert.match(txt,/https:\/\/docs\.inference\.net\/tools\/codex/);assert.match(txt,/no runtime or account test/);assert.ok(!txt.includes("Sail Research"));
 h.ids["filter-protocol"].value="responses_any";h.ids["filter-protocol"].events.change();assert.equal(h.visible().length,7);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,7);
});
test("stale fetched terms never keep pinned protocol in shortcut",async()=>{
 const body=structuredClone(protoData);body.offers[0].notes+=" changed";
 const h=harness({initial:protoData,body,now:protoAt,protocols:protoSnap,search:"?view=responses-docs"});
 await api.mount(h.win);assert.equal(h.visible().length,6);
});

const new26Packet=require("../docs/DOT-20261228-026-intake.json");
const new26Review=require("../docs/DOT-20261228-026-applicant-review.json");
const new26Data={...protoData,offers:new26Packet.candidates.map(c=>({...c.offer,value_usd:c.value_usd,value_basis:c.value_basis}))};
const new26Snapshot={schema_version:1,routes:new26Review.reviews.map(({provider,name,record_sha256,applicant_route,public_condition})=>({provider,name,record_sha256,applicant_route,public_condition}))};
const new26Map=api.applicantIndex(new26Snapshot,new26Data.offers);
test("Baseten personal review not an ordinary account or guaranteed no-card offer",()=>{
 const o=new26Data.offers.find(x=>x.provider==="Baseten"),s=api.effective(o,protoAt);
 assert.ok(api.matches(o,s,{applicant:"personal"},protoAt,new26Map));
 assert.ok(!api.matches(o,s,{applicant:"ordinary_account"},protoAt,new26Map));
 assert.ok(!api.matches(o,s,{applicant:"personal",card:"not_required"},protoAt,new26Map));
 assert.equal(o.value_usd,250);assert.match(o.amount,/OR \$500/);assert.match(o.notes,/one month/);
});
test("Byteful company and Deepgram product not ordinary personal, no stacking",()=>{
 const byte=new26Data.offers.find(x=>x.provider==="Byteful"),dg=new26Data.offers.find(x=>x.provider==="Deepgram");
 assert.equal(byte.value_usd,437.5);assert.match(byte.notes,/registered company/);assert.match(byte.notes,/KYC/);
 assert.equal(dg.value_usd,1000);assert.match(dg.notes,/marketing license/);assert.match(dg.notes,/not the existing \$200/);
 for(const o of [byte,dg])assert.ok(!api.matches(o,api.effective(o,protoAt),{applicant:"personal"},protoAt,new26Map));
 assert.ok(api.matches(byte,api.effective(byte,protoAt),{applicant:"bootstrapped_product_review",card:"not_required"},protoAt,new26Map));
});
test("Baseten Responses endpoint documented but Windows native Codex not proved",()=>{
 const o=new26Data.offers.find(x=>x.provider==="Baseten"),reg=require("../scripts/public-protocols.json"),p=reg.protocols.find(x=>x.provider==="Baseten");
 const ix=api.protocolIndex({schema_version:1,protocols:[p]},new26Data.offers);
 assert.equal(api.protocolInfo(o,protoAt,ix).level,"responses_endpoint");assert.match(p.scope,/macOS 13\+/);
 assert.ok(!api.matches(o,api.effective(o,protoAt),api.presetFromSearch("?view=codex-docs").filters,protoAt,new26Map,ix));
 assert.ok(api.matches(o,api.effective(o,protoAt),api.presetFromSearch("?view=responses-docs").filters,protoAt,new26Map,ix));
});

const periodData=historic;
const periodReg=require("./public-value-periods.json");
const periodAt=Date.parse("2026-12-28T12:00:00Z");
const periods=api.periodIndex(periodReg,periodData.offers);
test("value periods keep total, monthly allowance, subscription price and scenario distinct",()=>{
 const picked={};for(const o of periodData.offers){const p=api.periodInfo(o,periodAt,periods);if(p&&p!=="unreviewed")picked[p]=(picked[p]||0)+1;}
 for(const k of ["monthly_allowance","award_total","fixed_subscription","monthly_scenario","monthly_price_reference"])assert.ok(picked[k]>0);
});
test("Grok list-price reference isn't recurring credit",()=>{
 const o=periodData.offers.find(x=>x.provider==="Grok");
 assert.ok(api.matches(o,api.effective(o,periodAt),{period:"monthly_price_reference"},periodAt,undefined,undefined,periods));
 assert.ok(!api.matches(o,api.effective(o,periodAt),{period:"monthly_allowance"},periodAt,undefined,undefined,periods));
 assert.match(api.periodLabel(o,periodAt,periods),/duration unknown/);
});
test("changed, missing and stale period pin do not imply monthly eligibility",()=>{
 const o=periodData.offers.find(x=>x.provider==="Grok");
 assert.equal(api.periodInfo({...o,notes:o.notes+" changed"},periodAt,periods),"unreviewed");
 assert.equal(api.periodInfo(o,periodAt,new Map()),"unreviewed");
 assert.equal(api.periodInfo(o,Date.parse("2027-01-10T00:00:00Z"),periods),null);
 assert.ok(!api.matches({...o,notes:o.notes+" changed"},api.effective(o,periodAt),{period:"monthly_price_reference"},periodAt,undefined,undefined,periods));
});
test("duplicate or malformed period snapshot fails closed",()=>{
 assert.equal(api.periodIndex({...periodReg,periods:[...periodReg.periods,periodReg.periods[0]]},periodData.offers).size,0);
 assert.equal(api.periodIndex({...periodReg,periods:[{...periodReg.periods[0],period:"guaranteed_annual"}]},periodData.offers).size,0);
});
test("period-filtered export carries time basis and excludes wrong period",()=>{
 const s=api.publicShortlist(periodData.offers,{period:"monthly_price_reference"},periodAt,"test",undefined,undefined,periods);
 assert.equal(s.count,1);assert.match(s.text,/Grok/);assert.match(s.text,/Monthly list price only/);assert.doesNotMatch(s.text,/Kilo/);
 assert.match(s.text,/never add or annualize/);
});

test("full details default, compact is explicit and does not change filters or public export",async()=>{
 const h=harness({initial:valueFixture,body:valueFixture});await api.mount(h.win);
 const details=c=>c.children.find(n=>n.tag==="details");
 assert.ok(h.visible().every(c=>details(c).open===true));h.ids["prepare-shortlist"].events.click();const before=h.ids["shortlist-text"].value;
 h.ids["compact-toggle"].events.click();assert.equal(h.ids["compact-toggle"]["aria-pressed"],"true");
 assert.ok(h.visible().every(c=>details(c).open===false));assert.match(h.ids["compact-status"].textContent,/before applying/);
 assert.ok(h.visible().every(c=>c.children.some(n=>n.className==="meta claim-requirements")&&c.children.some(n=>n.className==="expiry")&&c.children.some(n=>n.className==="meta value-period")));
 assert.equal(h.ids["shortlist-text"].value,before);assert.equal(h.visible().length,11);
 h.ids["compact-toggle"].events.click();assert.ok(h.visible().every(c=>details(c).open===true));
});
test("individual open disclosure survives search and reset while compact mode is active",async()=>{
 const h=harness();await api.mount(h.win);const details=c=>c.children.find(n=>n.tag==="details");
 h.ids["compact-toggle"].events.click();const e=h.find("Epic");details(e).open=true;
 h.ids["filter-q"].value="Epic";h.ids["filter-q"].events.input();assert.equal(h.visible().length,1);assert.equal(details(e).open,true);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,7);assert.equal(details(e).open,true);
 assert.ok(h.visible().filter(x=>x!==e).every(c=>details(c).open===false));
});
test("cached legacy HTML without compact button still shows the evidence",async()=>{
 const h=harness({legacyHTML:true});await api.mount(h.win);assert.ok(!h.ids["compact-toggle"]);
 assert.ok(h.visible().every(c=>c.children.find(n=>n.tag==="details").open===true));
});

test("quick counts are independent of active filters and match direct personal/independent route",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow,applicants:applicantSnapshot,search:"?view=personal-no-card"});
 await api.mount(h.win);const counter=h.ids["view-count-personal-no-card"];
 assert.equal(counter.textContent,"(3)");assert.equal(counter.hidden,false);assert.equal(h.visible().length,3);
 h.ids["filter-q"].value="Not a real provider";h.ids["filter-q"].events.input();assert.equal(h.visible().length,0);assert.equal(counter.textContent,"(3)");
 h.ids["reset-filters"].events.click();assert.equal(counter.textContent,"(3)");
});
test("quick candidate counts hide unsafe old partial presets and never count stale/login-gated rows",async()=>{
 const h=harness({initial:applicantData,body:applicantData,now:applicantNow,applicants:applicantSnapshot,search:"?view=personal-no-card"});
 h.ids["filter-card"].options=[{value:""}];h.ids["view-count-personal-no-card"].hidden=true;await api.mount(h.win);
 assert.equal(h.ids["view-count-personal-no-card"].hidden,true);
 const filtered=structuredClone(applicantData);for(const o of filtered.offers)o.source_access="login_required";
 const counts=api.presetCounts(filtered.offers,applicantNow,applicantMap,null,null);
 assert.ok(Object.values(counts).every(v=>v===0));
 const later=Date.parse("2027-01-15T00:00:00Z");const aged=api.presetCounts(applicantData.offers,later,applicantMap,null,null);
 assert.ok(Object.entries(aged).filter(([k])=>k!=="core-unverified").every(([,v])=>v===0));
 assert.equal(aged["core-unverified"],applicantData.offers.filter(o=>api.coreInfo(o,later,new Map())?.screen==="unverified").length);
});
test("quick link markup has one hidden count per fixed view and no personal information",()=>{
 const h=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const ids=[...h.matchAll(/<span class="quick-count" id="view-count-([a-z-]+)" hidden><\/span>/g)].map(x=>x[1]);
 assert.equal(ids.length,13);assert.equal(new Set(ids).size,13);
});

test("actual generated metadata registries must all be accepted by browser",()=>{
 const html=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const load=name=>JSON.parse(html.match(new RegExp('<script type="application/json" id="'+name+'">([\\s\\S]*?)</script>'))[1]);
 const catalogue=load("snapshot");assert.deepEqual(catalogue,live);
 const time=Date.parse(catalogue.generated_at+"T00:00:00Z");
 const apps=load("applicant-snapshot"),protocols=load("protocol-snapshot"),periods=load("period-snapshot");
 const ai=api.applicantIndex(apps,catalogue.offers),pi=api.protocolIndex(protocols,catalogue.offers),vi=api.periodIndex(periods,catalogue.offers);
 assert.equal(ai.size,apps.routes.length,"actual applicant registry rejected");
 assert.equal(pi.size,protocols.protocols.length,"actual protocol registry rejected");
 assert.equal(vi.size,periods.periods.length,"actual value period registry rejected");
 for(const row of protocols.protocols){
  const o=catalogue.offers.find(x=>x.provider===row.provider&&x.name===row.name);
  assert.equal(api.protocolInfo(o,time,pi)?.source_url,row.source_url);
 }
});

test("DGrid protocol accepts exact host only; changed offer invalidates pin",()=>{
 const o={...protoData.offers[0],provider:"DGrid",name:"Synthetic DGrid project",evidence_url:"https://dgrid.ai/grants"};
 const row={...protoSnap.protocols[0],provider:o.provider,name:o.name,level:"codex_guide",source_url:"https://docs.dgrid.ai/ai-gateway/integrations/codex",scope:"Documentation only; no runtime or account test"};
 const snap={schema_version:1,protocols:[row]},ix=api.protocolIndex(snap,[o]);
 assert.equal(ix.size,1);assert.equal(api.protocolInfo(o,protoAt,ix)?.level,"codex_guide");
 for(const source_url of ["https://docs.dgrid.ai.evil.example/","https://dgrid.ai/","https://evil.example/"]){
  assert.equal(api.protocolIndex({...snap,protocols:[{...row,source_url}]},[o]).size,0);
 }
 assert.equal(api.protocolInfo({...o,notes:o.notes+" changed"},protoAt,ix),null);
});

test("actual generated protocol page quick views and export match snapshot on mount",async()=>{
 const html=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const load=name=>JSON.parse(html.match(new RegExp('<script type="application/json" id="'+name+'">([\\s\\S]*?)</script>'))[1]);
 const p=load("protocol-snapshot"),a=load("applicant-snapshot"),cat=load("snapshot");
 const time=Date.parse(cat.generated_at+"T00:00:00Z");
 const eligible=p.protocols.filter(row=>cat.offers.some(o=>o.name===row.name&&o.provider===row.provider&&api.effective(o,time).status==="pending"&&api.freshness(o,api.effective(o,time),time).kind==="recent"));
 const count=eligible.filter(x=>x.level==="codex_guide").length;
 const h=harness({initial:cat,body:cat,now:time,protocols:p,applicants:a,search:"?view=codex-docs"});
 await api.mount(h.win);assert.equal(h.visible().length,count);
 assert.equal(h.ids["view-count-codex-docs"].textContent,"("+count+")");
 h.ids["prepare-shortlist"].events.click();assert.match(h.ids["shortlist-count"].textContent,new RegExp("^"+count+" public shortlist"));
 if(eligible.some(x=>x.provider==="DGrid"))assert.match(h.ids["shortlist-text"].value,/DGrid/);
 h.ids["filter-protocol"].value="responses_any";h.ids["filter-protocol"].events.change();assert.equal(h.visible().length,eligible.length);
});

const actualRegion=()=>{
 const {readFileSync}=fs,h=readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const load=name=>JSON.parse(h.match(new RegExp('<script type="application/json" id="'+name+'">([\\s\\S]*?)</script>'))[1]);
 return {cat:load("snapshot"),reg:load("region-snapshot"),apps:load("applicant-snapshot"),proto:load("protocol-snapshot")};
};
test("actual six region constraints accepted without treating others as supported",()=>{
 const {cat,reg}=actualRegion(),time=Date.parse(cat.generated_at+"T00:00:00Z"),ix=api.regionIndex(reg,cat.offers);
 assert.equal(ix.size,reg.reviews.length);
 for(const row of reg.reviews){
  const o=cat.offers.find(x=>x.provider===row.provider&&x.name===row.name);
  assert.equal(api.regionInfo(o,time,ix).kind,row.kind);
  assert.match(api.regionLabel(api.regionInfo(o,time,ix)),/Mainland China/);
  assert.equal(api.regionInfo({...o,notes:o.notes+" changed"},time,ix).kind,"unreviewed");
 }
 const o=cat.offers.find(x=>x.status==="pending"&&!reg.reviews.some(r=>r.name===x.name&&r.provider===x.provider));
 assert.equal(api.regionInfo(o,time,ix).kind,"unreviewed");assert.match(api.regionLabel(api.regionInfo(o,time,ix)),/availability unknown/);
 assert.equal(api.regionInfo({...o,status:"dead"},time,ix),null);
});
test("region source must be exact and scope must match provider",()=>{
 const {cat,reg}=actualRegion();
 const row=reg.reviews[0];assert.ok(row);
 for(const bad of [{source_url:"https://evil.example"},{source_url:row.source_url+"?other=1"},{kind:"end_use_restricted"===row.kind?"service_unavailable":"end_use_restricted"},{kind:"supported"}]){
  assert.equal(api.regionIndex({...reg,reviews:[{...row,...bad}]},cat.offers).size,0);
 }
 assert.equal(api.regionIndex({...reg,reviews:[row,row]},cat.offers).size,0);
});
test("region reviews become unknown, never supported, after seven days or on future record",()=>{
 const {cat,reg}=actualRegion(),ix=api.regionIndex(reg,cat.offers);
 const rr=reg.reviews[0],o=cat.offers.find(x=>x.provider===rr.provider&&x.name===rr.name);
 const time=Date.parse(rr.reviewed_on+"T00:00:00Z");
 assert.equal(api.regionInfo(o,time+7*86400000,ix)?.kind,rr.kind);
 assert.equal(api.regionInfo(o,time+8*86400000,ix)?.kind,"unreviewed");
 assert.equal(api.regionInfo(o,time-1,ix)?.kind,"unreviewed");
 assert.equal(api.regionInfo({...o,source_access:"private_record"},time,ix),null);
});
test("actual region filter, visible compact constraint, and matching public export",async()=>{
 const {cat,reg,apps,proto}=actualRegion(),time=Date.parse(cat.generated_at+"T00:00:00Z");
 const h=harness({initial:cat,body:cat,now:time,regions:reg,applicants:apps,protocols:proto});await api.mount(h.win);
 assert.equal(h.visible().length,cat.offers.length);
 const f=h.ids["filter-region"];f.value="known_constraint";f.events.change();
 assert.equal(h.visible().length,reg.reviews.length);
 h.ids["compact-toggle"].events.click();
 assert.ok(h.visible().every(c=>c.children.find(n=>n.tag==="details").open===false&&c.children.some(n=>n.className.includes("region-constraint")&&!n.hidden&&n.textContent.includes("Mainland China"))));
 h.ids["prepare-shortlist"].events.click();assert.equal(h.ids["shortlist-count"].textContent,reg.reviews.length+" public shortlist record(s) · not claimed.");
 assert.match(h.ids["shortlist-text"].value,/Region source:/);
 for(const kind of ["service_unavailable","service_not_listed","purchase_region_not_listed","end_use_restricted"]){
  f.value=kind;f.events.change();assert.equal(h.visible().length,reg.reviews.filter(r=>r.kind===kind).length);
 }
 f.value="unreviewed";f.events.change();assert.ok(h.visible().every(c=>c.children.some(n=>n.className.includes("region-constraint")&&n.textContent.includes("availability unknown"))));
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,cat.offers.length);
 assert.equal(h.ids["view-count-codex-docs"].textContent,"("+proto.protocols.filter(p=>p.level==="codex_guide").length+")");
});
test("unreviewed region snapshot does not claim existing support, legacy does not impose new filter",async()=>{
 const {cat,reg}=actualRegion(),time=Date.parse(cat.generated_at+"T00:00:00Z");
 const h=harness({initial:cat,body:cat,now:time,regions:{schema_version:1,reviews:[{...reg.reviews[0],kind:"supported"}]}});
 await api.mount(h.win);const f=h.ids["filter-region"];f.value="known_constraint";f.events.change();assert.equal(h.visible().length,0);
 f.value="unreviewed";f.events.change();assert.ok(h.visible().length>0);
 const legacy=harness({initial:cat,body:cat,now:time,legacyHTML:true});await api.mount(legacy.win);assert.equal(legacy.visible().length,cat.offers.length);assert.ok(!legacy.ids["filter-region"]);
});

test("Wiro direct gateway metadata never implies tested Codex or access",()=>{
 const o={...protoData.offers[0],provider:"Wiro",name:"Synthetic startup",evidence_url:"https://wiro.ai/startups"};
 const row={...protoSnap.protocols[0],provider:o.provider,name:o.name,level:"responses_endpoint",source_url:"https://wiro.ai/docs/completions-api/",scope:"Public model detail metadata only; no runtime or account test"};
 const snap={schema_version:1,protocols:[row]},ix=api.protocolIndex(snap,[o]),st=api.effective(o,protoAt);
 assert.equal(ix.size,1);
 assert.equal(api.matches(o,st,{protocol:"responses_any"},protoAt,undefined,ix),true);
 assert.equal(api.matches(o,st,{protocol:"codex_guide"},protoAt,undefined,ix),false);
 const p=api.protocolInfo(o,protoAt,ix);assert.match(api.protocolLabel(p),/no runtime or account test/);
 assert.equal(api.protocolIndex({...snap,protocols:[{...row,source_url:"https://wiro.ai.evil.example/docs/completions-api/"}]},[o]).size,0);
});

const actualCore=()=>{
 const html=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const load=name=>JSON.parse(html.match(new RegExp('<script type="application/json" id="'+name+'">([\\s\\S]*?)</script>'))[1]);
 return {cat:load("snapshot"),core:load("core-snapshot")};
};
test("strict public core snapshot browser parity, no API protocol inference",()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),ix=api.coreIndex(core,cat.offers);
 assert.equal(ix.size,core.reviews.length);
 for(const row of core.reviews){
  const o=cat.offers.find(x=>x.provider===row.provider&&x.name===row.name);
  assert.equal(api.coreInfo(o,now,ix).screen,row.screen);
  assert.match(api.coreLabel(api.coreInfo(o,now,ix)),/No account, award or runtime confirmation/);
  assert.equal(api.coreInfo({...o,notes:o.notes+" changed"},now,ix).screen,"unverified");
  assert.equal(api.coreInfo({...o,source_access:"private_record"},now,ix),null);
 }
 const outside=cat.offers.find(x=>x.category!=="model-api");assert.equal(api.coreInfo(outside,now,ix),null);
});
test("strict core selector shows exact independent candidate, unknown and excluded counts",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),h=harness({initial:cat,body:cat,now,cores:core});
 const ix=api.coreIndex(core,cat.offers);assert.equal(ix.size,core.reviews.length);await api.mount(h.win);assert.equal(h.visible().length,cat.offers.length);
 const f=h.ids["filter-core"];
 const count=state=>cat.offers.filter(o=>api.coreInfo(o,now,ix)?.screen===state).length;
 for(const state of ["public_terms_candidate","unverified","excluded"]){f.value=state;f.events.change();assert.equal(h.visible().length,count(state));}
 const removed=cat.offers.filter(o=>api.coreInfo(o,now,ix)?.screen==="excluded"&&o.value_usd>=100);
 h.ids["prepare-shortlist"].events.click();assert.equal(h.ids["shortlist-count"].textContent,removed.length+" public review record(s) · not candidates.");
 if(removed.length){assert.match(h.ids["shortlist-text"].value,/Core API.*不符合/);assert.match(h.ids["shortlist-text"].value,/NOT an eligible shortlist/);}
 h.ids["compact-toggle"].events.click();assert.ok(h.visible().every(c=>c.children.some(x=>x.className.includes("core-review")&&!x.hidden)));
 f.value="public_terms_candidate";f.events.change();assert.equal(h.ids["shortlist-count"].textContent,count("public_terms_candidate")+" public shortlist record(s) · not claimed.");
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,cat.offers.length);assert.match(h.ids["core-summary"].textContent,/no account or award confirmation/);
});
function coreBox(card){return card.children.find(x=>x.className==="offer-details").children.find(x=>x.className.includes("core-evidence"));}
test("actual disqualified offer card exposes exact five evidence dimensions and direct sources",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),h=harness({initial:cat,body:cat,now,cores:core});
 await api.mount(h.win);
 const card=h.find("Infer This viewer"),box=coreBox(card);
 assert.equal(box.hidden,false);const ul=box.children.find(x=>x.tag==="ul");assert.equal(ul.children.length,5);
 const credit=ul.children.find(x=>x.textContent.includes("Documented mismatch"));
 assert.match(credit.textContent,/connected provider usage is billed separately/);
 assert.equal(credit.children[0].href,"https://docs.baseten.co/grid/manage");
 assert.ok(ul.children.some(x=>x.textContent.includes("Unverified / 待核")));
 h.events.focus();assert.equal(coreBox(card).children.find(x=>x.tag==="ul"),ul);
 h.setTime(now+8*86400000);h.events.focus();assert.equal(box.hidden,true);assert.equal(box.children.length,0);
});
test("core evidence not attached to changed offer or malformed registry",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z");
 const shifted=structuredClone(cat);shifted.offers.find(x=>x.provider==="Baseten").notes+=" Synthetic edit";
 let h=harness({initial:cat,body:shifted,now,cores:core});await api.mount(h.win);
 assert.equal(coreBox(h.find("Infer This viewer")).hidden,true);
 const invalid=structuredClone(core);invalid.reviews[0].checks.personal_no_company.source="javascript:alert(1)";
 h=harness({initial:cat,body:cat,now,cores:invalid});await api.mount(h.win);
 for(const card of h.visible()){const box=coreBox(card);assert.equal(box.hidden,true);assert.equal(box.children.length,0);}
});
test("strict quick views count and show candidate, unknown and excluded without conflating broad model APIs",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z");
 const ix=api.coreIndex(core,cat.offers),expected=api.presetCounts(cat.offers,now,null,null,null,null,ix);
 assert.equal(expected["core-candidate"],0);assert.equal(expected["core-unverified"],0);assert.equal(expected["core-excluded"],9);
 for(const [view,rows] of [["core-candidate",0],["core-unverified",0],["core-excluded",9]]){
  const h=harness({initial:cat,body:cat,now,cores:core,search:"?view="+view});
  await api.mount(h.win);assert.equal(h.visible().length,rows);
  assert.equal(h.ids["view-count-"+view].textContent,"("+rows+")");
  h.ids["prepare-shortlist"].events.click();
  if(view==="core-candidate"){assert.match(h.ids["shortlist-text"].value,/strict mainstream API public-terms shortlist/);assert.match(h.ids["result-count"].textContent,/No matching strict terms candidate/);}
  else assert.match(h.ids["shortlist-text"].value,/NOT an eligible shortlist/);
  h.ids["reset-filters"].events.click();assert.equal(h.visible().length,cat.offers.length);assert.equal(h.lastUrl(),"/WoolRadar/");
 }
});
test("changing strict core preset to broad filters removes strict share URL and label",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),h=harness({initial:cat,body:cat,now,cores:core,search:"?view=core-candidate"});
 await api.mount(h.win);assert.equal(h.visible().length,0);h.ids["filter-core"].value="";h.ids["filter-core"].events.change();
 assert.equal(h.lastUrl(),"/WoolRadar/");assert.match(h.ids["preset-status"].textContent,/Custom filters/);
 h.ids["prepare-shortlist"].events.click();assert.doesNotMatch(h.ids["shortlist-text"].value,/strict mainstream API public-terms shortlist/);
});
test("aged strict review view retains unknowns without pretending stale records are exportable",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z")+8*86400000,h=harness({initial:cat,body:cat,now,cores:core,search:"?view=core-unverified"});
 await api.mount(h.win);
 const expected=cat.offers.filter(o=>api.coreInfo(o,now,new Map())?.screen==="unverified").length;
 assert.equal(h.visible().length,expected);assert.equal(h.ids["view-count-core-unverified"].textContent,"("+expected+")");
 h.ids["prepare-shortlist"].events.click();assert.match(h.ids["shortlist-count"].textContent,/^0 public review/);
 assert.match(h.ids["shortlist-text"].value,/NOT an eligible shortlist/);
});
test("cached page missing core registry fails closed for strict deep link, reset explicitly opens history",async()=>{
 const {cat}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),h=harness({initial:cat,body:cat,now,search:"?view=core-candidate"});
 await api.mount(h.win);assert.equal(h.visible().length,0);assert.match(h.ids["preset-status"].textContent,/unavailable/);
 assert.equal(h.ids["view-count-core-candidate"].textContent,"");
 h.ids["prepare-shortlist"].events.click();assert.match(h.ids["shortlist-text"].value,/no shortlist/);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,cat.offers.length);assert.equal(h.lastUrl(),"/WoolRadar/");
});
test("strict missing amount record selectable for review but not exported or ranked",async()=>{
 const {cat,core}=actualCore(),now=Date.parse(cat.generated_at+"T00:00:00Z"),d=structuredClone(cat),o=d.offers.find(x=>x.provider==="Baseten");
 delete o.value_usd;delete o.value_basis;
 const h=harness({initial:cat,body:d,now,cores:core,search:"?view=core-unverified"});
 await api.mount(h.win);
 assert.ok(h.visible().includes(h.find(o.name)));assert.match(h.find(o.name).children.find(e=>e.className.includes("core-review")).textContent,/Evidence incomplete/);
 h.ids["prepare-shortlist"].events.click();assert.doesNotMatch(h.ids["shortlist-text"].value,/Infer This viewer/);
});
test("strict core stale/invalid snapshots cannot produce eligibility",()=>{
 const {cat,core}=actualCore(),ix=api.coreIndex(core,cat.offers),row=core.reviews[0],o=cat.offers.find(x=>x.provider===row.provider&&x.name===row.name);
 const now=Date.parse(row.reviewed_on+"T00:00:00Z");
 assert.equal(api.coreInfo(o,now+8*86400000,ix)?.screen,"unverified");
 assert.equal(api.coreInfo(o,now-86400000,ix)?.screen,"unverified");
 for(const bad of [{screen:"public_terms_candidate",blocked:[],unverified:[]},{reviewed_on:"bad"},{checks:{}},{vendor:"OpenAI",upstream_source:"https://fake.example/"}]){
  const tampered={schema_version:1,reviews:[{...row,...bad}]};
  assert.equal(api.coreIndex(tampered,cat.offers).size,0);
 }
 assert.equal(api.coreInfo(o,now,new Map()).screen,"unverified");
});
test("browser public privacy guard rejects synthetic contacts, balances and secret labels",()=>{
 const d=clone();
 for(const [field,value] of [["name","synthetic.person@example.invalid"],["evidence","Account balance still showed USD 987.65"],["notes","API key: synthetic_canary_123"],["notes","邀请码：synthetic_canary_123"]]){
  const bad=structuredClone(d);bad.offers[0][field]=value;assert.equal(api.validate(bad,now),false);
 }
});
test("browser rejects synthetic sensitive URL query and fragment before rendering",()=>{
 for(const url of ["https://example.invalid/?api_key=synthetic_canary","https://example.invalid/?INVITE%5Fcode=synthetic","https://example.invalid/#token=synthetic"]){
  const bad=clone();bad.offers[0].evidence_url=url;assert.equal(api.validate(bad,now),false);
 }
 const safe=clone();safe.offers[0].notes="Official nominal USD 100; no verified account award.";assert.equal(api.validate(safe,now),true);
});

test("README quick links are an exact ordered projection of live page and JS presets",()=>{
 const readme=fs.readFileSync(path.join(__dirname,"../README.md"),"utf8");
 const html=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const links=[...readme.matchAll(/\]\(https:\/\/lu403369069lu-prog\.github\.io\/WoolRadar\/\?view=([a-z-]+)\)/g)].map(m=>m[1]);
 const page=[...html.matchAll(/href="\?view=([^"]+)"/g)].map(m=>m[1]);
 const runtime=Object.keys(api.presetCounts([],now,null,null,null,null,null));
 assert.deepEqual(links,page);
 assert.deepEqual(page,runtime);
 assert.equal(new Set(links).size,links.length);
});
test("README identifies strict review views as nonrecommendations instead of broad model candidates",()=>{
 const readme=fs.readFileSync(path.join(__dirname,"../README.md"),"utf8");
 assert.match(readme,/\[Strict mainstream API public-terms candidates[^\]]*\]\([^)]*\?view=core-candidate\)/);
 assert.match(readme,/\[Strict API evidence missing[^\]]*not a recommendation[^\]]*\]\([^)]*\?view=core-unverified\)/);
 assert.match(readme,/\[Strict API documented mismatch[^\]]*not a recommendation[^\]]*\]\([^)]*\?view=core-excluded\)/);
 assert.match(readme,/\[Broad model API[^\]]*not strict eligibility[^\]]*\]\([^)]*\?view=model-api\)/);
 for(const id of ["core-unverified","core-excluded"]){
  const f=api.presetFromSearch("?view="+id).filters;
  assert.equal(f.freshness,"");assert.equal(f.value,"");
 }
 assert.match(readme,/may include aged evidence or unknown nominal values/);
 assert.match(readme,/export still requires recent public terms and a reviewed nominal value of at least USD 100/);
});

test("core snapshot browser rejects provider-source origin drift and non-default port",()=>{
 const {cat,core}=actualCore();
 const row=core.reviews.find(x=>x.provider==="Baseten");
 for(const bad of ["https://other.invalid/","https://www.baseten.co.other.invalid/","https://docs.baseten.co:8443/grid/manage"]){
  const snapshot=structuredClone(core);snapshot.reviews.find(x=>x.provider===row.provider).checks.general_api_credit_100.source=bad;
  assert.equal(api.coreIndex(snapshot,cat.offers).size,0,bad);
 }
 const good=structuredClone(core);
 good.reviews.find(x=>x.provider===row.provider).checks.general_api_credit_100.source="https://docs.baseten.co:443/grid/manage";
 assert.equal(api.coreIndex(good,cat.offers).size,core.reviews.length);
});
test("core snapshot browser rejects synthetic sensitive evidence reasons and paths",()=>{
 const {cat,core}=actualCore();
 for(const reason of ["Synthetic contact contact@example.invalid","Synthetic account balance was USD 987.65","Synthetic API key: synthetic_canary_123"]){
  const x=structuredClone(core);x.reviews[0].checks.mainland_api.reason=reason;
  assert.equal(api.coreIndex(x,cat.offers).size,0);
 }
 const x=structuredClone(core);x.reviews.find(r=>r.provider==="Baseten").checks.general_api_credit_100.source="https://docs.baseten.co/contact@example.invalid";
 assert.equal(api.coreIndex(x,cat.offers).size,0);
});
test("core snapshot upstream source must use default HTTPS port and reviewed origin",()=>{
 const {cat,core}=actualCore(),row=core.reviews.find(r=>r.provider==="OpenAI");
 const synthetic=structuredClone(row);synthetic.checks.upstream_model={state:"supported",reason:"Synthetic test only",source:"https://openai.com/"};
 synthetic.vendor="OpenAI";synthetic.upstream_source="https://developers.openai.com:443/api/reference/";
 synthetic.blocked=Object.keys(synthetic.checks).filter(k=>synthetic.checks[k].state==="excluded");
 synthetic.unverified=Object.keys(synthetic.checks).filter(k=>synthetic.checks[k].state==="unverified");
 // Preserve the actual nominal-credit floor logic, and derive the review state.
 const o=cat.offers.find(o=>o.provider===row.provider&&o.name===row.name);
 if(!["direct_credit","reviewed_credit"].includes(o.value_basis)&&!synthetic.blocked.includes("general_api_credit_100")&&!synthetic.unverified.includes("general_api_credit_100"))synthetic.unverified.push("general_api_credit_100");
 synthetic.screen=synthetic.blocked.length?"excluded":synthetic.unverified.length?"unverified":"public_terms_candidate";
 const snap={schema_version:1,reviews:[synthetic]};
 assert.equal(api.coreIndex(snap,cat.offers).size,1);
 for(const source of ["https://developers.openai.com:8443/api/reference/","https://developers.openai.com/contact@example.invalid","https://developers.openai.com.other.invalid/"]){
  assert.equal(api.coreIndex({schema_version:1,reviews:[{...synthetic,upstream_source:source}]},cat.offers).size,0);
 }
});
test("invalid core evidence snapshot hides misleading links and fails closed to review; history retained",async()=>{
 const {cat,core}=actualCore(),bad=structuredClone(core),now=Date.parse(cat.generated_at+"T00:00:00Z");
 bad.reviews.find(r=>r.provider==="Baseten").checks.general_api_credit_100.source="https://other.invalid/synthetic";
 const h=harness({initial:cat,body:cat,now,cores:bad,search:"?view=core-excluded"});
 await api.mount(h.win);
 assert.equal(h.visible().length,0);
 assert.equal(h.ids["view-count-core-candidate"].textContent,"(0)");
 assert.equal(h.ids["view-count-core-unverified"].textContent,"(9)");
 h.ids["reset-filters"].events.click();
 assert.equal(h.visible().length,cat.offers.length);
 const box=coreBox(h.find("Infer This viewer"));
 assert.equal(box.hidden,true);
 assert.equal(box.children.length,0);
});

// Use the actual public date-only offer, not a fixture with an invented cutoff.
const devinDateOffer=live.offers.find(o=>o.provider==="Devin"&&o.name==="Free with ChatGPT promotion");
for(const [name,change,accepted] of [
 ["unchanged",o=>{},true],
 ["removed",o=>o.expires_at=null,false],
 ["extended",o=>o.expires_at="2027-02-01",false],
 ["earlier",o=>o.expires_at="2027-01-02",true],
 ["same-day exact",o=>{o.deadline_at="2027-01-03T16:00:00Z";o.deadline_source=o.evidence_url;},true],
 ["extended exact",o=>{o.expires_at="2027-02-01";o.deadline_at="2027-02-01T16:00:00Z";o.deadline_source=o.evidence_url;},false],
])test("actual date-only deadline "+name,async()=>{
 const end=Date.parse("2027-01-04T00:00:00Z"),body=structuredClone(live);
 assert.ok(devinDateOffer&&devinDateOffer.expires_at&&!devinDateOffer.deadline_at);
 change(body.offers.find(o=>o.provider===devinDateOffer.provider&&o.name===devinDateOffer.name));
 assert.ok(api.validate(body,end));
 const h=harness({initial:live,body,now:end});
 await api.mount(h.win);
 assert.deepEqual([/Fetched/.test(h.ids["source-status"].textContent), h.badge(h.find(devinDateOffer.name))], [accepted,"已到期 Expired"]);
 assert.equal(h.visible().length,live.offers.length);
 h.ids["filter-status"].value="pending";h.ids["filter-status"].events.change();
 assert.ok(!h.visible().includes(h.find(devinDateOffer.name)));
 h.ids["reset-filters"].events.click();
 assert.equal(h.visible().length,live.offers.length);
});

test("actual catalogue model text search finds Astra references, not offers of access",async()=>{
 const snap=id=>JSON.parse(html.match(new RegExp('<script type="application/json" id="'+id+'">([\\s\\S]*?)<\\/script>'))[1]);
 const h=harness({initial:live,body:live,now:liveNow,protocols:snap("protocol-snapshot"),cores:snap("core-snapshot")});
 await api.mount(h.win);
 const q=h.ids["filter-q"];q.value="AsTrA";q.events.input();
 const names=h.visible().map(c=>c.children[0].children[0].textContent.trim());
 assert.deepEqual(names.sort(),live.offers.filter(o=>["Runware","OpenRouter","OpenAI","Grok","DGrid","Wiro"].includes(o.provider)&&/astra/i.test([o.notes,o.evidence,api.protocolInfo(o,liveNow,api.protocolIndex(snap("protocol-snapshot"),live.offers))?.scope].join(" "))).map(o=>o.name).sort());
 assert.equal(h.visible().length,6);
 h.ids["filter-core"].value="public_terms_candidate";h.ids["filter-core"].events.change();
 assert.equal(h.visible().length,0);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,48);
});
test("actual protocol-only Astra text does not survive a changed record or stale review",()=>{
 const snap=JSON.parse(html.match(/<script type="application\/json" id="protocol-snapshot">([\s\S]*?)<\/script>/)[1]);
 const index=api.protocolIndex(snap,live.offers);
 const o=live.offers.find(o=>o.provider==="OpenRouter");
 assert.ok(o&&!/astra/i.test(o.notes+o.evidence)&&/astra/i.test(api.protocolInfo(o,liveNow,index).scope));
 assert.equal(api.matches(o,api.effective(o,liveNow),{q:"astra"},liveNow,undefined,index),true);
 const changed={...o,notes:o.notes+" Modified copy."};
 assert.equal(api.matches(changed,api.effective(changed,liveNow),{q:"astra"},liveNow,undefined,index),false);
 const later=liveNow+8*86400000;
 assert.equal(api.matches(o,api.effective(o,later),{q:"astra"},later,undefined,index),false);
});

test("text search disclosure distinguishes references from model access",()=>{assert.match(html,/id="search-scope"[^>]*>[^<]*A match is not access/);assert.match(html,/id="filter-q"[^>]*aria-describedby="search-scope"/);assert.match(fs.readFileSync(path.join(__dirname,"../README.md"),"utf8"),/Text matches do not establish access/);});

test("jump to results anchors keep warnings between filters and results",()=>{
 const h=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8");
 const jump=h.indexOf('href="#results-start"'),filters=h.indexOf('id="filters"'),target=h.indexOf('id="results-start"'),core=h.indexOf('id="core-summary"'),count=h.indexOf('id="result-count"'),offers=h.indexOf('id="offers"');
 assert.ok(jump>=0&&jump<filters&&filters<target&&target<core&&core<count&&count<offers);
 assert.equal((h.match(/id="results-start"/g)||[]).length,1);
 assert.match(h,/<h2 id="results-start" tabindex="-1">/);
 assert.ok(h.indexOf("Applicant routes reflect public prerequisites",target)>target&&h.indexOf("Applicant routes reflect public prerequisites",target)<core);
 assert.ok(h.indexOf("Region records describe only documented",target)>target&&h.indexOf("Region records describe only documented",target)<core);
 assert.match(h,/<a href="#quick-views">[^<]+<\/a>/);
 assert.match(h,/<nav id="quick-views" tabindex="-1"/);
});
test("jump links documented without changing fixed quick view queries",()=>{
 const readme=fs.readFileSync(path.join(__dirname,"../README.md"),"utf8");
 assert.match(readme,/Jump to results \/ 跳到结果/);
 assert.match(readme,/does not change the current filters or establish eligibility/);
});

test("catalogue privacy rejects encoded URL data and nested sensitive parameters",()=>{
 const bad=["https://example.invalid/#%74oken=synthetic_canary","https://example.invalid/?contact=synthetic.person%40example.invalid","https://example.invalid/?next=https%3A%2F%2Fother.invalid%2F%3Ftoken%3Dsynthetic_canary","https://example.invalid/#account_id=synthetic_canary","https://example.invalid/#%2574oken%253Dsynthetic_canary","https://example.invalid/?x=%FF"];
 for(const url of bad){const d=clone();d.offers[0].evidence_url=url;assert.equal(api.validate(d,now),false);}
 for(const url of ["https://example.invalid/docs#api-reference","https://example.invalid/docs?lang=en","https://example.invalid/docs/%E4%B8%AD%E6%96%87"]){const d=clone();d.offers[0].evidence_url=url;assert.equal(api.validate(d,now),true);}
});

// Real catalogue evidence links should survive routine focus/timer updates.
test("actual region and protocol source links keep identity on refresh and clear when stale",async()=>{
 const {cat,reg,apps,proto}=actualRegion(),time=Date.parse(cat.generated_at+"T00:00:00Z");
 const h=harness({initial:cat,body:cat,now:time,regions:reg,applicants:apps,protocols:proto});
 await api.mount(h.win);
 const recv=reg.reviews[0],prov=proto.protocols.find(p=>reg.reviews.some(r=>r.provider===p.provider&&r.name===p.name))??proto.protocols[0];
 const findCard=(row)=>h.find(row.name),section=(card,cls)=>card.children.find(n=>n.className.includes(cls));
 const region=section(findCard(recv),"region-constraint"),protocol=section(findCard(prov),"protocol-docs");
 const link=(box)=>box.children.at(-1);
 const a=link(region),b=link(protocol);assert.equal(a.href,recv.source_url);assert.equal(b.href,prov.source_url);
 h.events.focus();assert.equal(link(region),a,"region link recreated on focus refresh");assert.equal(link(protocol),b,"protocol link recreated on focus refresh");
 const timer=[...h.timers.values()][0];h.setTime(time+60000);timer.f();
 assert.equal(link(region),a);assert.equal(link(protocol),b);
 h.setTime(time+8*86400000);h.events.focus();
 assert.ok(region.hidden||region.textContent.includes("availability unknown"));
 assert.equal(region.children.length,0);assert.equal(protocol.hidden,true);assert.equal(protocol.children.length,0);
});

// The public shortlist is copied into other agents. A timer-only change to
// the timestamp must not write the readonly textarea again.
test("frozen catalogue shortlist remains stable during timer and focus, updates on expiry and reopen",async()=>{
 const time=Date.parse("2026-12-30T12:16:00Z"),h=harness({initial:historic,body:historic,now:time});
 await api.mount(h.win);
 const show=h.ids["prepare-shortlist"],area=h.ids["shortlist-text"],count=h.ids["shortlist-count"];
 h.ids["filter-q"].value="Replit";h.ids["filter-q"].events.input();show.events.click();
 const first=area.value;assert.match(first,/Replit/);assert.match(first,/As of 2026-12-30T12:16:00.000Z/);
 const timer=[...h.timers.values()][0];h.setTime(time+60000);timer.f();
 assert.equal(area.value,first,"timestamp-only refresh overwrites the copyable list");
 h.setTime(time+120000);h.events.focus();assert.equal(area.value,first);
 const end=Date.parse(historic.offers.find(o=>o.provider==="Replit").deadline_at);
 h.setTime(end);h.events.focus();
 assert.ok(!/^\d+\. Replit —/m.test(area.value));assert.match(count.textContent,/^0 public shortlist/);
 assert.notEqual(area.value,first);
 const empty=area.value;h.setTime(end+60000);h.events.focus();assert.equal(area.value,empty);
 show.events.click();show.events.click();assert.match(area.value,new RegExp(new Date(end+60000).toISOString().replace(/\./g,"\\.")));
});

// A slow successful fetch must not reset controls on an identical catalogue.
for(const changed of [false,true])test("deferred fetched catalogue "+(changed?"updates changed original":"preserves unchanged cards and expanded state"),async()=>{
 const h=harness({initial:live,now:liveNow});
 let resolve;h.win.fetch=()=>new Promise(r=>{resolve=r;});
 const inFlight=api.mount(h.win),before=h.find("Holiday two-month Pro offer");
 const details=before.children.find(n=>n.className==="offer-details");
 details.open=false;
 h.ids["filter-q"].value="Replit";h.ids["filter-q"].events.input();
 const latest=structuredClone(live);
 if(changed)latest.offers.find(o=>o.provider==="Replit").notes+=" Updated public note.";
 resolve({ok:true,json:async()=>latest});await inFlight;
 const after=h.find("Holiday two-month Pro offer");
 assert.match(h.ids["source-status"].textContent,/Fetched/);assert.equal(h.visible().length,1);
 if(changed){assert.notEqual(after,before);assert.match(after.children.find(n=>n.className==="offer-details").children.find(n=>n.className==="meta").textContent,/Updated public note/);}
 else{assert.equal(after,before,"unchanged fetch replaced a live card");assert.equal(details.open,false);}
});

// A role=status live region must not be rewritten by unchanged background refresh.
test("actual status count only mutates for changed results including exact expiry",async()=>{
 const time=Date.parse("2026-12-30T14:16:00Z");
 const h=harness({initial:historic,body:historic,now:time,search:"?view=soon"});
 const el=h.ids["result-count"];let writes=0,value=el.textContent;
 Object.defineProperty(el,"textContent",{get:()=>value,set:x=>{writes++;value=x;}});
 await api.mount(h.win);
 assert.match(value,/^2 of 48/);const initialWrites=writes;
 h.events.focus();
 assert.equal(writes,initialWrites,"focus rewrites an unchanged historic status");
 h.setTime(time+60000);[...h.timers.values()][0].f();
 assert.equal(writes,initialWrites,"minute timer rewrites unchanged historic status");
 const end=Date.parse(historic.offers.find(o=>o.provider==="Replit").deadline_at);
 h.setTime(end);h.events.focus();
 assert.match(value,/^1 of 48/);assert.equal(writes,initialWrites+1);
 h.events.focus();assert.equal(writes,initialWrites+1);
 h.ids["reset-filters"].events.click();assert.match(value,/^48 of 48/);assert.equal(writes,initialWrites+2);
});

test("actual catalogue keeps expired history after not-expired records in default and nominal sort",()=>{
 const t=Date.parse("2026-12-31T03:46:00+08:00");
 for(const mode of ["","value"]){
  const ordered=[...live.offers].sort((a,b)=>api.compareOffers(a,b,mode,t));
  const statuses=ordered.map(o=>api.effective(o,t).status);
  const firstDead=statuses.indexOf("dead");
  assert.ok(firstDead>0);
  assert.ok(statuses.slice(firstDead).every(s=>s==="dead"));
  assert.equal(ordered.length,48);
 }
});
test("exact Replit deadline moves record behind unexpired unknown-deadline records; history filter still works",async()=>{
 const row=historic.offers.find(o=>o.provider==="Replit"&&o.name==="Holiday two-month Pro offer");
 const end=Date.parse(row.deadline_at);
 assert.ok(Number.isFinite(end));
 const h=harness({initial:historic,body:historic,now:end-1});
 await api.mount(h.win);
 assert.equal(h.visible().length,48);
 assert.match(h.visible()[0].children[0].children[0].textContent,/Holiday two-month/);
 h.setTime(end);h.events.focus();
 const firstArchived=h.visible().findIndex(c=>/Expired|Dead/i.test(h.badge(c)));
 assert.ok(firstArchived>0);
 assert.ok(h.visible().slice(firstArchived).every(c=>/Expired|Dead/i.test(h.badge(c))));
 h.ids["filter-status"].value="dead";h.ids["filter-status"].events.change();
 assert.ok(h.visible().some(c=>c.children[0].children[0].textContent.includes("Holiday two-month")));
 assert.ok(h.visible().every(c=>/Expired|Dead/i.test(h.badge(c))));
 h.ids["reset-filters"].events.click();
 assert.equal(h.visible().length,48);
});

// An edited view must not look like the original shareable preset.
test("actual personal preset detaches its URL after manual value filter change",async()=>{
 const h=harness({initial:live,body:live,now:liveNow,search:"?view=personal-no-card&rev=abc",applicants:liveApplicantSnapshot});
 await api.mount(h.win);
 const val=h.ids["filter-value"];assert.equal(val.value,"100");assert.equal(h.visible().length,3);
 val.value="1000";val.events.change();
 assert.equal(h.visible().length,0);
 assert.equal(h.lastUrl(),"/WoolRadar/?rev=abc");
 assert.match(h.ids["preset-status"].textContent,/Custom filters/);
});
test("typed search never leaves a misleading preset URL or embeds the query",async()=>{
 const h=harness({initial:historic,body:historic,now:Date.parse("2026-12-31T04:16:00Z"),search:"?view=soon&rev=abc"});
 await api.mount(h.win);
 h.ids["filter-q"].value="Replit";h.ids["filter-q"].events.input();
 assert.equal(h.visible().length,1);
 assert.equal(h.lastUrl(),"/WoolRadar/?rev=abc");
 assert.match(h.ids["preset-status"].textContent,/Custom filters/);
 h.ids["reset-filters"].events.click();assert.equal(h.visible().length,48);
 assert.equal(h.ids["preset-status"].textContent,"");
});
test("no-op filter change keeps fixed preset, later sort change detaches it",async()=>{
 const h=harness({initial:historic,body:historic,now:Date.parse("2026-12-31T04:16:00Z"),search:"?view=soon&rev=abc"});
 await api.mount(h.win);h.ids["filter-value"].events.change();assert.equal(h.lastUrl(),null);
 h.ids["filter-sort"].value="value";h.ids["filter-sort"].events.change();
 assert.equal(h.lastUrl(),"/WoolRadar/?rev=abc");assert.match(h.ids["preset-status"].textContent,/Custom filters/);
});

// Actual 48-record catalogue, modeled DOM detachment. Not a browser.
test("expiry reorder leaves focused unaffected card connected",async()=>{
 const end=Date.parse("2027-01-01T07:59:00Z");
 const h=harness({initial:historic,body:historic,now:end-5000});
 await api.mount(h.win);
 const list=h.ids.offers;
 const card=h.find("Epic Games Store holiday free game");
 assert.ok(card&&!card.hidden);
 const leaf={};let detached=0;
 h.win.document.activeElement=leaf;
 card.contains=x=>x===leaf;
 const old=list.replaceChildren.bind(list);
 list.replaceChildren=(...nodes)=>{if(list.children.includes(card))detached++;old(...nodes);};
 list.insertBefore=(node,ref)=>{if(node===card)detached++;list.children=list.children.filter(x=>x!==node);list.children.splice(ref===null?list.children.length:list.children.indexOf(ref),0,node);};
 for(const node of list.children)Object.defineProperty(node,"nextSibling",{get(){return list.children[list.children.indexOf(node)+1]??null;}});
 list.append=(node)=>{if(node===card)detached++;list.children=list.children.filter(x=>x!==node);list.children.push(node);};
 assert.match(h.find("Holiday two-month Pro offer").children[0].children[1].textContent,/Pending/);
 h.setTime(end);h.events.focus();
 assert.equal(list.children.length,48);
 assert.equal(new Set(list.children).size,48);
 assert.match(h.find("Holiday two-month Pro offer").children[0].children[1].textContent,/Expired/);
 const expected=[...historic.offers].sort((a,b)=>api.compareOffers(a,b,"",end)).map(o=>o.name);
 const actual=list.children.map(c=>c.children[0].children[0].textContent.trim());
 assert.deepEqual(actual,expected);
 assert.equal(detached,0,"unaffected focused card should not be detached");
});

// DOT-217: exercise all actual catalogue cards through every known live cut-off
// in both supported orders. This is modeled DOM, not a real-browser result.
test("all 48 focus anchors across live deadlines and both sorts",async()=>{
 const ends=[...new Set(live.offers.filter(o=>o.status!=="dead"&&(o.deadline_at||o.expires_at)).map(o=>o.deadline_at?Date.parse(o.deadline_at):Date.parse(o.expires_at+"T00:00:00Z")+86400000))];
 let samples=0,detachedTotal=0,wrongOrder=0,wrongCount=0;
 for(const end of ends)for(const mode of ["","value"])for(let j=0;j<live.offers.length;j++){
  const h=harness({initial:live,body:live,now:end-1});
  await api.mount(h.win);h.ids["filter-sort"].value=mode;h.ids["filter-sort"].events.change();
  const list=h.ids.offers,card=list.children[j],leaf={};let detached=0;
  h.win.document.activeElement=leaf;card.contains=x=>x===leaf;
  const old=list.replaceChildren.bind(list);
  list.replaceChildren=(...nodes)=>{if(list.children.includes(card))detached++;old(...nodes);};
  list.insertBefore=(node,ref)=>{if(node===card)detached++;list.children=list.children.filter(x=>x!==node);let i=ref===null?list.children.length:list.children.indexOf(ref);assert.ok(i>=0);list.children.splice(i,0,node);};
  for(const node of list.children)Object.defineProperty(node,"nextSibling",{get(){return list.children[list.children.indexOf(node)+1]??null;}});
  h.setTime(end);h.events.focus();samples++;
  const expect=[...live.offers].sort((a,b)=>api.compareOffers(a,b,mode,end)).map(o=>o.name);
  const got=list.children.map(c=>c.children[0].children[0].textContent.trim());
  wrongCount+=Number(list.children.length!==48||new Set(list.children).size!==48);
  wrongOrder+=Number(JSON.stringify(got)!==JSON.stringify(expect));
  detachedTotal+=detached;
 }
 console.log(JSON.stringify({samples,detachedTotal,wrongOrder,wrongCount,deadlines:ends.length}));
 assert.equal(samples,ends.length*2*48);
 assert.equal(wrongCount,0);assert.equal(wrongOrder,0);assert.equal(detachedTotal,0);
});

// The visual list can intentionally include records that aren't exportable.
// Make the count difference explicit inside the copied evidence and visible summary.
test("actual catalogue explains shortlist omission without exposing excluded rows",async()=>{
 const {cat,core}=actualCore(),time=Date.parse("2027-01-05T00:00:00Z");
 const h=harness({initial:cat,body:cat,now:time,cores:core,search:"?view=core-unverified"});
 await api.mount(h.win);
 h.ids["prepare-shortlist"].events.click();
 const shown=h.visible().length,out=api.publicShortlist(cat.offers,api.presetFromSearch("?view=core-unverified").filters,time,"fixture",undefined,undefined,undefined,undefined,api.coreIndex(core,cat.offers));
 assert.ok(shown>out.count,"actual catalogue must reproduce unequal counts");
 const skipped=shown-out.count;
 assert.match(out.text,new RegExp(skipped+" of "+shown+" matching record\\(s\\) omitted"));
 assert.match(h.ids["shortlist-text"].value,new RegExp(skipped+" of "+shown+" matching record\\(s\\) omitted"));
 assert.match(h.ids["shortlist-count"].textContent,new RegExp(skipped+" of "+shown+" matching record\\(s\\) omitted"));
 assert.equal((out.text.match(/^\d+\. /gm)||[]).length,out.count);
 h.ids["filter-core"].value="public_terms_candidate";h.ids["filter-core"].events.change();
 assert.equal(h.visible().length,0);assert.doesNotMatch(h.ids["shortlist-count"].textContent,/ omitted/);
});

// Direct export helper should keep rejecting malformed rows before invoking
// identity-based filters, even when the omission count now uses visual matching.
test("shortlist omission accounting ignores malformed identities before filter lookup",()=>{
 const good=live.offers.find(o=>o.provider==="Replit");
 const invalid=[{...good,name:null},{...good,provider:7},{...good,name:" "},{...good,notes:null},{...good,amount:null},null,17];
 for(const filters of [{applicant:"personal"},{core:"unverified"},{region:"known_constraint"},{protocol:"responses_any"},{}]){
  const r=api.publicShortlist(invalid,filters,liveNow,"fixture",new Map(),new Map(),new Map(),new Map(),new Map());
  assert.equal(r.count,0);
  assert.doesNotMatch(r.text,/matching record\(s\) omitted/);
 }
});

test("search field has concise visible label distinct from evidence disclaimer",()=>{
 const field=html.match(/<input id="filter-q"[^>]*>/)?.[0];
 assert.ok(field);
 assert.match(field,/aria-labelledby="search-label"/);
 assert.match(field,/aria-describedby="search-scope"/);
 assert.equal((html.match(/id="search-label"/g)||[]).length,1);
 assert.equal((html.match(/id="search-scope"/g)||[]).length,1);
 assert.match(html,/<label><span id="search-label">Search text \/ 搜索文本<\/span><input id="filter-q"[^>]*><small id="search-scope">[^<]*A match is not access[^<]*<\/small><\/label>/);
});

test("changed deferred fetch preserves unaffected card identity, disclosure and focus",async()=>{
 const h=harness({initial:live,now:liveNow});
 let resolve;h.win.fetch=()=>new Promise(r=>{resolve=r;});
 const run=api.mount(h.win),list=h.ids.offers;
 const oldCards=[...list.children],read=h.find("Epic Games Store holiday free game"),changed=h.find("Holiday two-month Pro offer");
 const details=c=>c.children.find(n=>n.className==="offer-details");
 details(read).open=false;details(changed).open=false;
 const focus={};read.contains=x=>x===focus;h.win.document.activeElement=focus;
 let detached=0;
 const old=list.replaceChildren.bind(list);list.replaceChildren=(...nodes)=>{if(list.children.includes(read))detached++;old(...nodes);};
 list.replaceChild=(node,prev)=>{if(prev===read)detached++; const i=list.children.indexOf(prev);assert.ok(i>=0);list.children[i]=node;};
 const latest=structuredClone(live);latest.offers.find(o=>o.provider==="Replit").notes+=" Updated public note.";
 resolve({ok:true,json:async()=>latest});await run;
 const updated=h.find("Holiday two-month Pro offer");
 assert.notEqual(updated,changed);assert.match(details(updated).children.find(n=>n.className==="meta").textContent,/Updated public note/);
 assert.equal(details(updated).open,false,"changed card lost disclosure choice");
 assert.equal(h.find("Epic Games Store holiday free game"),read,"unrelated card replaced");
 assert.equal(details(read).open,false);assert.equal(detached,0);
 assert.equal(list.children.filter(x=>oldCards.includes(x)).length,live.offers.length-1);
 assert.equal(list.children.length,live.offers.length);assert.match(h.ids["source-status"].textContent,/Fetched/);
});
test("deferred fetch adds one new record and preserves all unaffected disclosures",async()=>{
 const h=harness({initial:live,now:liveNow});
 let resolve;h.win.fetch=()=>new Promise(r=>{resolve=r;});
 const run=api.mount(h.win),list=h.ids.offers,oldCards=[...list.children];
 const card=h.find("Epic Games Store holiday free game"),detail=card.children.find(n=>n.className==="offer-details");detail.open=false;
 const latest=structuredClone(live),extra={...latest.offers.find(o=>o.provider==="Replit"),name:"Synthetic new public record"};
 latest.offers.push(extra);
 assert.equal(api.validate(latest,liveNow),true);
 resolve({ok:true,json:async()=>latest});await run;
 assert.match(h.ids["source-status"].textContent,/Fetched/);
 assert.equal(list.children.length,live.offers.length+1);
 assert.equal(new Set(list.children).size,live.offers.length+1);
 assert.equal(list.children.filter(n=>oldCards.includes(n)).length,live.offers.length);
 assert.equal(h.find("Epic Games Store holiday free game"),card);assert.equal(detail.open,false);
 assert.ok(h.find(extra.name));
});

// Live record and rendered status stay consistent; no historical fixture can revive a closed record.
test("recorded dead offers remain archived, excluded from current shortlist",()=>{
 const p=live.offers.find(o=>o.provider==="Replit"&&o.name==="Holiday two-month Pro offer");
 assert.ok(p);assert.equal(p.status,"dead");assert.equal(api.publicShortlist([p],{},liveNow).count,0);
 assert.equal(api.effective(p,Date.parse(p.deadline_at)-1).status,"dead");
 const embedded=JSON.parse(html.match(/<script type="application\/json" id="period-snapshot">([\s\S]*?)<\/script>/)[1]);
 assert.ok(!embedded.periods.some(o=>o.provider==="Replit"));
 const index=api.periodIndex(embedded,live.offers);assert.equal(index.size,embedded.periods.length);
 assert.ok(index.size>0);
});
