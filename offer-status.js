(function(root) {
  "use strict";
  const STATUS = ["verified","pending","dead"];
  const SOURCES = {first_hand:"First-hand test / 历史实测",account_decision:"Account or decision record / 账户或决定",official_terms:"Official terms / 官方条款",unverified:"Unverified / 待核"};
  const ACCESS = {private_record:"Evidence on file; public link is a reference",login_required:"Evidence requires login; not publicly reproducible",public_source:"Public source",unknown:"Access not established"};
  const CATEGORY = {"ai-credits":"AI / API (unclassified)","model-api":"Model inference API / 模型推理","search-api":"Search & research API / 搜索研究","coding-agent":"Coding agent / 编程代理","compute":"Cloud compute / 算力","voice-api":"Voice API / 语音","residential-ip":"Residential IP","games":"Games","community":"Community","other":"Other"};
  const AI_CATEGORIES=new Set(["ai-credits","model-api","search-api","coding-agent","compute","voice-api"]);
  const VALUE_BASIS={direct_credit:"Advertised credit",price_equivalent:"Usage equivalent",reviewed_credit:"Credit subject to approval",reviewed_maximum:"Approval-based maximum",subscription_value:"Subscription value",typical_lower_reference:"Typical award lower reference"};
  const PERIOD={award_total:"Advertised total grant/credit (not monthly) / 单次总额",monthly_allowance:"Monthly allowance/value (not annual) / 月度额度",fixed_subscription:"Fixed-duration subscription value / 固定订阅期",monthly_scenario:"Calculated 30-day usage scenario / 30天假设",monthly_price_reference:"Monthly list price only; award duration unknown / 月价参考",unreviewed:"Period unreviewed / 时段待核"};
  const ROUTES={"signup":"New signup","account_verification":"Signup + verification","business_email":"Eligible business email","existing_subscription":"Existing eligible subscription","eligible_account_opt_in":"Eligible API account + data-sharing opt-in","reviewed_project":"Project review","reviewed_application":"Application review","reviewed_startup":"Startup review","reviewed_research":"Research proposal & eligibility","backed_startup":"VC / accelerator backing"};
  const CARDS={"not_required":"No card in published terms","required":"Card required by terms","conditional":"Card depends on conditions","unknown":"Card requirement unconfirmed"};
  const APPLICANT={ordinary_account:"Ordinary account",existing_subscription:"Eligible existing subscription",personal_review_explicit:"Personal use expressly accepted for review / 个人审核",individual_project_explicit:"Explicit independent project",independent_research_explicit:"Explicit independent research",open_source_maintainer_or_project:"OSS project or maintainer",team_project_solo_unknown:"Team; solo unclear",startup_required:"Startup required",bootstrapped_product_review:"Bootstrapped product review / 自筹产品审核",investor_backing_required:"Qualifying investor backing",business_email_required:"Business email required",institutional_research_required:"Research affiliation required",specialized_project_required:"Specific specialized project required",ambassador_activity_required:"Ambassador public activity required",data_sharing_required:"Training data sharing required",application_eligibility_unclear:"Application eligibility unclear",unreviewed_or_changed:"Route unreviewed or changed"};
  const PERSONAL=new Set(["ordinary_account","personal_review_explicit","individual_project_explicit","independent_research_explicit"]);
  const PROTOCOL={native_responses:"First-party Responses docs",codex_guide:"Provider Codex guide",responses_endpoint:"Responses endpoint docs only"};
  const PROTOCOL_HOSTS={"Inference.net":["docs.inference.net"],"Requesty":["docs.requesty.ai"],"OpenRouter":["openrouter.ai","www.openrouter.ai"],"Runware":["runware.ai"],"Sail Research":["docs.sailresearch.com"],"OpenAI":["developers.openai.com"],"Baseten":["docs.baseten.co"],"DGrid":["docs.dgrid.ai"],"Wiro":["wiro.ai"]};
  const REGION_LABELS={service_unavailable:"Official service unavailable / 官方服务不支持",service_not_listed:"Not in supported service list / 未列入服务支持地区",purchase_region_not_listed:"Not in purchase list / 未列入购买地区",end_use_restricted:"Specific export/end-use limits / 特定出口及用途限制",unreviewed:"Unreviewed, stale or changed; availability unknown / 待复核，不等于可用"};
  const REGION_RULES={
    "OpenAI":["service_unavailable","https://help.openai.com/en/articles/7947663-chatgpt-and-openai-api-supported-countries-and-territories"],
    "DGrid":["service_not_listed","https://docs.dgrid.ai/ai-gateway/supported-regions"],
    "Lambda":["purchase_region_not_listed","https://docs.lambda.com/platform/troubleshooting-billing-issues/"],
    "AMD":["end_use_restricted","https://www.amd.com/zh-cn/developer/resources/cloud-access/amd-developer-cloud.html"]
  };
  const PRESET_COMMON={status:"pending",source:"official_terms",access:"public_source",freshness:"recent",value:"100"};
  const PRESETS={
    "core-candidate":{label:"Strict mainstream API / 御三家严格条款候选",filters:{core:"public_terms_candidate"}},
    "core-unverified":{label:"Strict API evidence missing / 待核（非推荐）",filters:{core:"unverified",freshness:"",value:""}},
    "core-excluded":{label:"Strict API documented mismatch / 不符合（非推荐）",filters:{core:"excluded",freshness:"",value:""}},
    "personal-no-card":{label:"Personal or independent, no card in terms",filters:{applicant:"personal",card:"not_required"}},
    "individual-project":{label:"Explicit individual project",filters:{applicant:"individual_project_explicit"}},
    "independent-research":{label:"Explicit independent research",filters:{applicant:"independent_research_explicit"}},
    "oss":{label:"Open-source project or maintainer",filters:{applicant:"open_source_maintainer_or_project"}},
    "bootstrapped":{label:"Bootstrapped product review; independent eligibility not established",filters:{applicant:"bootstrapped_product_review"}},
    "model-api":{label:"Model API candidates; check conditions",filters:{category:"model-api"}},
    "codex-docs":{label:"Third-party Codex setup documented; not runtime-tested",filters:{protocol:"codex_guide"}},
    "responses-docs":{label:"Responses API documented; not runtime-tested",filters:{protocol:"responses_any"}},
    "sharing-required":{label:"Mandatory training data sharing",filters:{applicant:"data_sharing_required"}},
    "soon":{label:"Known cutoff within seven days",filters:{expiry:"soon"}}
  };
  // No arbitrary search terms, identity, or account state are read from the URL.
  function presetFromSearch(search){
    if(typeof search!=="string")return null;
    const ids=new URLSearchParams(search).getAll("view");
    if(ids.length!==1||!own(PRESETS,ids[0]))return null;
    const p=PRESETS[ids[0]];
    return {id:ids[0],label:p.label,filters:{...PRESET_COMMON,...p.filters}};
  }
  const CLAIM=["claim_route","card_requirement"];
  const VALUE=["value_usd","value_basis"];
  const BASIC = ["name","provider","amount","status","expires_at","evidence","evidence_url","notes"];
  const META = ["source_type","source_access","evidence_date","category","deadline_at","deadline_source"];
  const own = (obj,k)=>typeof k==="string"&&Object.prototype.hasOwnProperty.call(obj,k);
  const isDate = s => typeof s==="string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && !s.startsWith("0000") && Number.isFinite(Date.parse(s+"T00:00:00Z")) && new Date(Date.parse(s+"T00:00:00Z")).toISOString().slice(0,10)===s;
  const isInstant = s => typeof s==="string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(s) && isDate(s.slice(0,10)) && Number.isFinite(Date.parse(s)) && new Date(Date.parse(s)).toISOString()===s.replace("Z",".000Z");
  const norm=s=>s.trim().normalize("NFC").toLowerCase();
  const key=o=>JSON.stringify([norm(o.provider),norm(o.name)]);
  const cleanURL=s=>{
    if(typeof s!=="string"||/[\s<>"'\\\u0000-\u001f\u007f-\u009f]/u.test(s))return false;
    try{const u=new URL(s);return u.protocol==="https:"&&u.hostname.includes(".")&&!u.username&&!u.password;}catch{return false;}
  };
  const deadline=o=>o.deadline_at ? Date.parse(o.deadline_at) : o.expires_at ? Date.parse(o.expires_at+"T00:00:00Z")+86400000 : null;
  function effective(o,now=Date.now()){
    const end=deadline(o);
    if(o.status==="dead")return {status:"dead",label:"已失效 Dead",reason:"Recorded dead; not available",end};
    if(!Number.isFinite(now))return {status:"pending",label:"待复核 Review",reason:"Clock invalid",end};
    if(end!==null&&now>=end)return {status:"dead",label:"已到期 Expired",reason:"Recorded deadline reached",end};
    if(o.status==="verified")return {status:"verified",label:"历史实测 Historical",reason:"Historical evidence only; current eligibility and availability not confirmed",end};
    return {status:"pending",label:"待核实 Pending",reason:"Not confirmed usable",end};
  }
  // Conservative public-data guard; reject without echoing matched strings.
  function privateField(field,value){
    if(typeof value!=="string")return false;
    if(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i.test(value)||/\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/.test(value)||/(?:api[ _-]?key|secret[ _-]?key|access token|invite code|invitation code|redemption code|密钥|邀请码|兑换码)\s*[:=：]\s*[A-Za-z0-9_-]{8,}/i.test(value)||/(?:account balance\s*(?:still\s+)?(?:showed|was|is|[:=])\s*|(?:账户|账号|我的)余额\s*(?:显示|为|是|[:：=])?\s*)(?:USD\s*|[$¥￥])?\s*\d+(?:[.,]\d+)?/i.test(value))return true;
    if(field==="evidence_url"||field==="deadline_source")try{const u=new URL(value),bad=new Set(["key","apikey","secret","token","accesstoken","refreshtoken","code","invite","invitecode","invitation","invitationcode","redeem","redemptioncode","email","account","accountid","userid","password","referralcode","ref"]);if(u.username||u.password||[...u.searchParams.keys()].some(k=>bad.has(k.toLowerCase().replace(/[^a-z0-9]/g,"")))||/(?:token|key|invite|code|email|password)=/i.test(u.hash))return true;
      let decoded=value;
      for(let depth=0;depth<4;depth++){
        if(privateField("decoded-text",decoded))return true;
        for(const m of decoded.matchAll(/[?&#;]([^?&#;=]+)=/g))if(bad.has(m[1].toLowerCase().replace(/[^a-z0-9]/g,"")))return true;
        if(!/%[0-9a-fA-F]{2}/.test(decoded))return false;
        let next;try{next=decodeURIComponent(decoded.replace(/%(?![0-9a-fA-F]{2})/g,"%25"));}catch{return true;}
        if(next===decoded)return false;
        decoded=next;
      }
      return true;
    }catch{}
    return false;
  }
  function validate(data,now=Date.now(),minDate="2026-12-19"){
    if(!data||typeof data!=="object"||Array.isArray(data)||Object.keys(data).sort().join(",")!=="fail_closed_rule,generated_at,offers,schema_version,status_legend"||data.schema_version!==1||
      !isDate(data.generated_at)||data.generated_at<minDate||Date.parse(data.generated_at+"T00:00:00Z")>now||!Number.isFinite(now)||!Array.isArray(data.offers)||!data.offers.length||data.offers.length>500||
      typeof data.fail_closed_rule!=="string"||!data.fail_closed_rule.trim()||!data.status_legend||Object.keys(data.status_legend).sort().join(",")!=="dead,pending,verified"||!Object.values(data.status_legend).every(v=>typeof v==="string"&&v.trim()))return false;
    if(Object.entries(data).some(([k,v])=>privateField("field",k)||privateField(k,v))||Object.entries(data.status_legend).some(([k,v])=>privateField("field",k)||privateField(k,v)))return false;
    const seen=new Set(),fieldSets=[[],VALUE,CLAIM,[...VALUE,...CLAIM]].map(extra=>[...BASIC,...META,...extra].sort().join(","));
    for(const o of data.offers){
      if(!o||typeof o!=="object"||Array.isArray(o)||!fieldSets.includes(Object.keys(o).sort().join(","))||
        !["name","provider","amount","evidence","notes"].every(k=>typeof o[k]==="string"&&o[k].trim()&&o[k].length<=20000)||
        !STATUS.includes(o.status)||!cleanURL(o.evidence_url)||!(o.expires_at===null||isDate(o.expires_at))||
        !own(SOURCES,o.source_type)||!own(ACCESS,o.source_access)||!own(CATEGORY,o.category)||
        !(o.evidence_date===null||(isDate(o.evidence_date)&&Date.parse(o.evidence_date+"T00:00:00Z")<=now))||
        (o.status==="verified"&&(o.source_type!=="first_hand"||o.evidence_date===null))||
        !(o.deadline_at===null||(isInstant(o.deadline_at)&&o.deadline_at.slice(0,10)===o.expires_at))||
        !(o.deadline_source===null||cleanURL(o.deadline_source))||
        ((o.deadline_at===null)!==(o.deadline_source===null)))return false;
      if(own(o,"value_usd")&&((o.value_usd===null)!==(o.value_basis===null)||
        (o.value_usd!==null&&(!Number.isFinite(o.value_usd)||o.value_usd<=0||o.value_usd>100000000||!own(VALUE_BASIS,o.value_basis)))))return false;
      if(own(o,"claim_route")&&(!own(ROUTES,o.claim_route)||!own(CARDS,o.card_requirement)||!["official_terms","first_hand"].includes(o.source_type)))return false;
      if(Object.entries(o).some(([field,value])=>privateField("field",field)||privateField(field,value)))return false;
      const k=key(o);if(seen.has(k))return false;seen.add(k);
    }
    return true;
  }
  // A new catalogue build never refreshes an individual evidence record.
  // Calendar-day age is measured in UTC, independent of visitor time zone.
  function freshness(o,state,now){
    if(state.status==="dead")return {kind:"archive",label:"Archived / 历史失效"};
    if(!Number.isFinite(now)||!isDate(o.evidence_date))return {kind:"recheck",label:"Evidence date unknown; re-check / 待复核"};
    const age=Math.floor(now/86400000)-Math.floor(Date.parse(o.evidence_date+"T00:00:00Z")/86400000);
    if(age<0)return {kind:"recheck",label:"Future evidence date; re-check / 待复核"};
    if(age>7)return {kind:"recheck",age,label:age+" days since evidence; re-check / 需复核"};
    const type=o.source_type==="official_terms"?"Official terms read; not claimed":o.status==="verified"?"Historical first-hand test; not a current guarantee":"Evidence recorded; not confirmed";
    return {kind:"recent",age,label:type+" · "+age+" day(s) ago"};
  }
  function publicApplicant(o,now){
    return !!o&&o.status==="pending"&&o.source_type==="official_terms"&&o.source_access==="public_source"&&cleanURL(o.evidence_url)&&knownValue(o)&&o.value_usd>=100&&effective(o,now).status==="pending"&&freshness(o,effective(o,now),now).kind==="recent";
  }
  function sameRecord(a,b){
    if(!a||!b)return false;
    const keys=Object.keys(a);
    return keys.length===Object.keys(b).length&&keys.every(k=>own(b,k)&&Object.is(a[k],b[k]));
  }
  // CI builds the route snapshot only from exact reviewed record hashes.
  // Runtime compares against the validated embedded catalogue, not name alone.
  function applicantIndex(snapshot,baseline){
    const out=new Map();
    if(!snapshot||Object.keys(snapshot).sort().join(",")!=="routes,schema_version"||snapshot.schema_version!==1||!Array.isArray(snapshot.routes)||snapshot.routes.length>500||!Array.isArray(baseline))return out;
    const original=new Map(baseline.map(o=>[key(o),o]));
    for(const r of snapshot.routes){
      if(!r||Object.keys(r).sort().join(",")!=="applicant_route,name,provider,public_condition,record_sha256"||![r.provider,r.name,r.public_condition].every(x=>typeof x==="string"&&x.trim())||!own(APPLICANT,r.applicant_route)||r.applicant_route==="unreviewed_or_changed"||typeof r.record_sha256!=="string"||!/^[a-f0-9]{64}$/.test(r.record_sha256))return new Map();
      const k=key(r),o=original.get(k);
      if(out.has(k)||!o||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!knownValue(o)||o.value_usd<100)return new Map();
      out.set(k,{record:{...o},route:r.applicant_route,condition:r.public_condition});
    }
    return out;
  }
  function applicantInfo(o,now,index){
    if(!publicApplicant(o,now))return null;
    const r=index instanceof Map?index.get(key(o)):undefined;
    return r&&sameRecord(o,r.record)?{route:r.route,condition:r.condition}:{route:"unreviewed_or_changed",condition:"Recheck current public terms before classification."};
  }
  function applicantLabel(o,now,index){
    const r=applicantInfo(o,now,index);
    return r?"Applicant: "+APPLICANT[r.route]+" · "+r.condition+" · individual eligibility not established":"Applicant: outside current public screen";
  }
  // Documentation is independent from grant eligibility, model access and runtime validation.
  function protocolIndex(snapshot,baseline){
    const out=new Map();
    if(!snapshot||Object.keys(snapshot).sort().join(",")!=="protocols,schema_version"||snapshot.schema_version!==1||!Array.isArray(snapshot.protocols)||snapshot.protocols.length>500||!Array.isArray(baseline))return out;
    const original=new Map(baseline.map(o=>[key(o),o]));
    for(const p of snapshot.protocols){
      if(!p||Object.keys(p).sort().join(",")!=="level,name,provider,record_sha256,reviewed_on,scope,source_url"||![p.provider,p.name,p.scope].every(x=>typeof x==="string"&&x.trim()&&x.length<=2000)||!own(PROTOCOL,p.level)||!isDate(p.reviewed_on)||typeof p.record_sha256!=="string"||!/^[a-f0-9]{64}$/.test(p.record_sha256)||!cleanURL(p.source_url)||!own(PROTOCOL_HOSTS,p.provider)||!PROTOCOL_HOSTS[p.provider].includes(new URL(p.source_url).hostname))return new Map();
      const k=key(p),o=original.get(k);
      if(out.has(k)||!o||p.provider!==o.provider||p.name!==o.name||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!knownValue(o)||o.value_usd<100||!["compute","model-api"].includes(o.category))return new Map();
      out.set(k,{record:{...o},review:{...p}});
    }
    return out;
  }
  function protocolInfo(o,now,index){
    if(!publicApplicant(o,now)||!(index instanceof Map))return null;
    const p=index.get(key(o));if(!p||!sameRecord(o,p.record))return null;
    const age=Math.floor(now/86400000)-Math.floor(Date.parse(p.review.reviewed_on+"T00:00:00Z")/86400000);
    return age>=0&&age<=7?p.review:null;
  }
  function protocolLabel(p){
    return "API docs: "+PROTOCOL[p.level]+" · checked "+p.reviewed_on+" UTC · no runtime or account test · "+p.scope;
  }
  // Exact-record period review: when fetched offer changes, do not retain the prior classification.
  function periodIndex(snapshot,baseline){
    const out=new Map();
    if(!snapshot||Object.keys(snapshot).sort().join(",")!=="periods,schema_version"||snapshot.schema_version!==1||!Array.isArray(snapshot.periods)||snapshot.periods.length>500||!Array.isArray(baseline))return out;
    const original=new Map(baseline.map(o=>[key(o),o]));
    for(const r of snapshot.periods){
      if(!r||Object.keys(r).sort().join(",")!=="name,period,provider,record_sha256,review_note"||![r.provider,r.name,r.review_note].every(x=>typeof x==="string"&&x.trim()&&x.length<=2000)||!own(PERIOD,r.period)||r.period==="unreviewed"||typeof r.record_sha256!=="string"||!/^[a-f0-9]{64}$/.test(r.record_sha256))return new Map();
      const k=key(r),o=original.get(k);
      if(out.has(k)||!o||r.provider!==o.provider||r.name!==o.name||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!knownValue(o)||o.value_usd<100)return new Map();
      out.set(k,{record:{...o},period:r.period});
    }
    return out;
  }
  function periodInfo(o,now,index){
    if(!publicApplicant(o,now))return null;
    const r=index instanceof Map?index.get(key(o)):undefined;
    return r&&sameRecord(o,r.record)?r.period:"unreviewed";
  }
  function periodLabel(o,now,index){
    const p=periodInfo(o,now,index);return p?"Value period: "+PERIOD[p]:"Value period: outside current public review";
  }
  // Only explicit public mainland-China evidence is reviewed. Never infer support
  // from lack of a restriction, or a universal service ban from purchase/end-use rules.
  function regionIndex(snapshot,baseline){
    const out=new Map();
    if(!snapshot||Object.keys(snapshot).sort().join(",")!=="reviews,schema_version"||snapshot.schema_version!==1||!Array.isArray(snapshot.reviews)||snapshot.reviews.length>500||!Array.isArray(baseline))return out;
    const original=new Map(baseline.map(o=>[key(o),o]));
    for(const r of snapshot.reviews){
      if(!r||Object.keys(r).sort().join(",")!=="kind,name,provider,record_sha256,reviewed_on,scope,source_url"||![r.provider,r.name,r.scope].every(v=>typeof v==="string"&&v.trim()&&v.length<=2000)||!isDate(r.reviewed_on)||typeof r.record_sha256!=="string"||!/^[a-f0-9]{64}$/.test(r.record_sha256)||!own(REGION_RULES,r.provider)||REGION_RULES[r.provider][0]!==r.kind||REGION_RULES[r.provider][1]!==r.source_url||!cleanURL(r.source_url))return new Map();
      const k=key(r),o=original.get(k);
      if(out.has(k)||!o||o.provider!==r.provider||o.name!==r.name||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!knownValue(o)||o.value_usd<100)return new Map();
      out.set(k,{record:{...o},review:{...r}});
    }
    return out;
  }
  function regionInfo(o,now,index){
    if(!o||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!knownValue(o)||o.value_usd<100||effective(o,now).status!=="pending")return null;
    const r=index instanceof Map?index.get(key(o)):undefined;
    const age=r?Math.floor(now/86400000)-Math.floor(Date.parse(r.review.reviewed_on+"T00:00:00Z")/86400000):NaN;
    if(publicApplicant(o,now)&&r&&sameRecord(o,r.record)&&age>=0&&age<=7)return r.review;
    return {kind:"unreviewed"};
  }
  function regionLabel(r){
    return "Mainland China / 中国大陆: "+REGION_LABELS[r.kind]+(r.kind==="unreviewed"?"":" · "+r.scope+" · checked "+r.reviewed_on+" UTC");
  }
  // Derived strict review is distinct from nominal value and protocol labels.
  const CORE_DIMS=["personal_no_company","no_passport","mainland_api","upstream_model","general_api_credit_100"];
  const CORE_NAMES={personal_no_company:"Personal without company / 无公司个人",no_passport:"No passport / 无护照",mainland_api:"Mainland API access / 大陆API",upstream_model:"Genuine upstream / 原厂真模型",general_api_credit_100:"General API credit ≥US$100 / 通用额度"};
  const CORE_STATES={public_terms_candidate:"Public terms candidate / 五项条款满足",unverified:"Evidence incomplete / 待核",excluded:"Documented mismatch / 不符合"};
  const CORE_VENDOR_HOSTS={OpenAI:["openai.com","www.openai.com","help.openai.com","developers.openai.com","platform.openai.com"],Anthropic:["anthropic.com","www.anthropic.com","support.anthropic.com","docs.anthropic.com","platform.claude.com","support.claude.com"],Google:["google.com","ai.google.dev","cloud.google.com","developers.google.com","support.google.com"]};
  // Mirror the per-provider reviewed source policy in public_core_review.py.
  // Inspect the origin even on a generated snapshot: a public HTTPS link
  // alone is not evidence for the named grant. This is not source authentication.
  const CORE_PROVIDER_HOSTS={OpenAI:CORE_VENDOR_HOSTS.OpenAI,"Sail Research":["sailresearch.com","www.sailresearch.com","docs.sailresearch.com"],Requesty:["requesty.ai","www.requesty.ai","docs.requesty.ai"],Runware:["runware.ai","www.runware.ai"],OpenRouter:["openrouter.ai","www.openrouter.ai"],Baseten:["baseten.co","www.baseten.co","docs.baseten.co"],DGrid:["dgrid.ai","docs.dgrid.ai"],Wiro:["wiro.ai"]};
  const coreFloor=o=>knownValue(o)&&o.value_usd>=100&&["direct_credit","reviewed_credit"].includes(o.value_basis);
  function coreSource(s,hosts){
    if(!cleanURL(s)||privateField("evidence_url",s)||!Array.isArray(hosts))return false;
    const u=new URL(s);
    return !u.search&&!u.hash&&!u.port&&hosts.includes(u.hostname);
  }
  function coreIndex(snapshot,baseline){
    const out=new Map();
    if(!snapshot||Object.keys(snapshot).sort().join(",")!=="reviews,schema_version"||snapshot.schema_version!==1||!Array.isArray(snapshot.reviews)||snapshot.reviews.length>500||!Array.isArray(baseline))return out;
    const original=new Map(baseline.map(o=>[key(o),o]));
    for(const r of snapshot.reviews){
      if(!r||Object.keys(r).sort().join(",")!=="blocked,checks,name,provider,record_sha256,reviewed_on,screen,unverified,upstream_source,vendor"||![r.provider,r.name].every(v=>typeof v==="string"&&v.trim())||!isDate(r.reviewed_on)||typeof r.record_sha256!=="string"||!/^[a-f0-9]{64}$/.test(r.record_sha256)||!own(CORE_STATES,r.screen)||!Array.isArray(r.blocked)||!Array.isArray(r.unverified)||!r.checks||Object.keys(r.checks).sort().join(",")!==[...CORE_DIMS].sort().join(","))return new Map();
      const k=key(r),o=original.get(k);
      if(out.has(k)||!o||r.provider!==o.provider||r.name!==o.name||o.category!=="model-api"||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!own(CORE_PROVIDER_HOSTS,r.provider))return new Map();
      for(const d of CORE_DIMS){const c=r.checks[d];if(!c||Object.keys(c).sort().join(",")!=="reason,source,state"||!["supported","unverified","excluded"].includes(c.state)||typeof c.reason!=="string"||!c.reason.trim()||c.reason.length>1000||privateField("reason",c.reason)||(c.source===null?c.state!=="unverified":!coreSource(c.source,CORE_PROVIDER_HOSTS[r.provider])))return new Map();}
      const blocked=CORE_DIMS.filter(d=>r.checks[d].state==="excluded");
      const missing=CORE_DIMS.filter(d=>r.checks[d].state==="unverified");
      if(!coreFloor(o)&&!blocked.includes("general_api_credit_100")&&!missing.includes("general_api_credit_100"))missing.push("general_api_credit_100");
      const derived=blocked.length?"excluded":missing.length?"unverified":"public_terms_candidate";
      if(JSON.stringify(blocked)!==JSON.stringify(r.blocked)||JSON.stringify(missing)!==JSON.stringify(r.unverified)||r.screen!==derived)return new Map();
      if(r.checks.upstream_model.state==="supported"){
        if(!own(CORE_VENDOR_HOSTS,r.vendor)||!coreSource(r.upstream_source,CORE_VENDOR_HOSTS[r.vendor]))return new Map();
      }else if(r.vendor!==null||r.upstream_source!==null)return new Map();
      out.set(k,{record:{...o},review:{...r}});
    }
    return out;
  }
  function coreInfo(o,now,index){
    if(!o||o.category!=="model-api"||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||effective(o,now).status!=="pending")return null;
    const r=index instanceof Map?index.get(key(o)):undefined;
    const age=r?Math.floor(now/86400000)-Math.floor(Date.parse(r.review.reviewed_on+"T00:00:00Z")/86400000):NaN;
    if(freshness(o,effective(o,now),now).kind==="recent"&&r&&sameRecord(o,r.record)&&age>=0&&age<=7)return r.review;
    return {screen:"unverified",blocked:[],unverified:[...CORE_DIMS],reviewed_on:null,checks:{},vendor:null,upstream_source:null};
  }
  function coreLabel(c){
    const labels=ids=>ids.map(d=>CORE_NAMES[d]).join("; ");
    return "Core API / 核心："+CORE_STATES[c.screen]+(c.blocked.length?" · Blocked: "+labels(c.blocked):"")+(c.unverified.length?" · Missing: "+labels(c.unverified):"")+(c.reviewed_on?" · checked "+c.reviewed_on+" UTC":" · Recheck current record")+" · No account, award or runtime confirmation.";
  }
  function matches(o,state,filters,now,applicants,protocols,periods,regions,cores){
    const q=(filters.q||"").trim().normalize("NFC").toLowerCase();
    if(q){
      // Text discovery includes public evidence and current pinned protocol descriptions.
      // A textual reference is not evidence of model entitlement.
      const pr=protocolInfo(o,now,protocols);
      if(![o.name,o.provider,o.amount,SOURCES[o.source_type],CATEGORY[o.category],o.evidence,o.notes,pr?.scope].some(x=>typeof x==="string"&&x.normalize("NFC").toLowerCase().includes(q)))return false;
    }
    if(filters.status&&filters.status!==state.status)return false;
    if(filters.source&&filters.source!==o.source_type)return false;
    if(filters.access&&filters.access!==o.source_access)return false;
    if(filters.category&&(filters.category==="ai-all"?!AI_CATEGORIES.has(o.category):filters.category!==o.category))return false;
    if(filters.freshness&&filters.freshness!==freshness(o,state,now).kind)return false;
    if(filters.value){const min=Number(filters.value);if(!Number.isFinite(min)||min<=0||!knownValue(o)||state.status==="dead"||o.value_usd<min)return false;}
    if(filters.basis&&(!knownValue(o)||state.status==="dead"||o.value_basis!==filters.basis))return false;
    if(filters.period&&periodInfo(o,now,periods)!==filters.period)return false;
    if(filters.route&&(state.status==="dead"||o.claim_route!==filters.route))return false;
    if(filters.applicant){const a=applicantInfo(o,now,applicants);if(!a||(filters.applicant==="personal"?!PERSONAL.has(a.route):a.route!==filters.applicant))return false;}
    if(filters.core){const c=coreInfo(o,now,cores);if(!c||c.screen!==filters.core)return false;}
    if(filters.region){const r=regionInfo(o,now,regions);if(!r||(filters.region==="known_constraint"?r.kind==="unreviewed":r.kind!==filters.region))return false;}
    if(filters.protocol){const p=protocolInfo(o,now,protocols);if(!p||(filters.protocol!=="responses_any"&&p.level!==filters.protocol))return false;}
    if(filters.card&&(state.status==="dead"||(o.card_requirement??"unknown")!==filters.card))return false;
    if(filters.expiry==="known"&&state.end===null)return false;
    if(filters.expiry==="unknown"&&state.end!==null)return false;
    if(filters.expiry==="soon"&&(state.status==="dead"||state.end===null||state.end<=now||state.end-now>7*86400000))return false;
    return true;
  }
  // Counts use the same public preset matcher, not the user's active filter or identity.
  function presetCounts(offers,now,applicants,protocols,periods,regions,cores){
    const counts={};
    for(const [id,preset] of Object.entries(PRESETS)){
      const f={...PRESET_COMMON,...preset.filters};
      counts[id]=offers.filter(o=>matches(o,effective(o,now),f,now,applicants,protocols,periods,regions,cores)).length;
    }
    return counts;
  }
  function knownValue(o){return !!o&&Number.isFinite(o.value_usd)&&o.value_usd>0&&o.value_usd<=100000000&&own(VALUE_BASIS,o.value_basis);}
  function claimLabel(o){return own(ROUTES,o.claim_route)?ROUTES[o.claim_route]+" · "+CARDS[o.card_requirement]+" · eligibility not established":"Claim route / card terms unclassified";}
  function valueLabel(o){
    if(!knownValue(o))return "Unranked: no reviewed numerical value / 未定量";
    return VALUE_BASIS[o.value_basis]+": US$"+o.value_usd.toLocaleString("en-US",{maximumFractionDigits:2})+" · not a claimed balance; see conditions";
  }
  function compareOffers(a,b,mode,now){
    const ea=effective(a,now),eb=effective(b,now);
    // Expired records remain searchable, but never crowd ahead of unexpired history.
    // This is ordering only, not evidence of availability or applicant eligibility.
    const aa=ea.status==="dead",ab=eb.status==="dead";
    if(aa!==ab)return aa?1:-1;
    if(mode==="value"){
      const va=ea.status!=="dead"&&knownValue(a)?a.value_usd:-Infinity;
      const vb=eb.status!=="dead"&&knownValue(b)?b.value_usd:-Infinity;
      if(va!==vb)return va>vb?-1:1;
    }
    return (deadline(a)??Infinity)-(deadline(b)??Infinity)||a.name.localeCompare(b.name);
  }
  function expiryLabel(o){
    if(o.deadline_at)return "Official campaign cutoff: "+o.deadline_at.replace("T"," ").replace("Z"," UTC")+" (individual offers may expire sooner)";
    return o.expires_at ? "Date only: "+o.expires_at+" (time unknown; UTC day-end used)" : "Unknown / no confirmed deadline";
  }
  // Deliberately narrower than the visual list; no private or account-held
  // records go into a shareable shortlist. Browser never posts or stores it.
  function publicShortlist(offers,filters={},now=Date.now(),snapshotMode="catalogue snapshot",applicants,protocols,periods,regions,cores){
    if(!Array.isArray(offers)||!Number.isFinite(now)||!Number.isFinite(new Date(now).valueOf()))return {count:0,text:"No shortlist: catalogue or clock unavailable."};
    // Reject malformed direct-helper inputs before identity-based filters.
    // Valid but non-exportable records can still contribute to omission counts.
    const matched=offers.filter(o=>o&&typeof o==="object"&&["name","provider","amount","notes"].every(k=>typeof o[k]==="string"&&o[k].trim())&&own(CATEGORY,o.category)&&matches(o,effective(o,now),filters,now,applicants,protocols,periods,regions,cores));
    const picked=matched.filter(o=>{
      if(!["name","provider","amount","notes"].every(k=>typeof o[k]==="string"&&o[k].trim())||!own(CATEGORY,o.category)||o.status!=="pending"||o.source_type!=="official_terms"||o.source_access!=="public_source"||!cleanURL(o.evidence_url)||!knownValue(o)||o.value_usd<100)return false;
      const state=effective(o,now);
      return state.status==="pending"&&freshness(o,state,now).kind==="recent";
    }).sort((a,b)=>compareOffers(a,b,filters.sort,now));
    const line=v=>String(v??"unknown").replace(/[\r\n\t]+/g," ").trim();
    const coreReviewExport=filters.core==="unverified"||filters.core==="excluded";
    const header=[coreReviewExport?"WoolRadar core screening evidence — NOT an eligible shortlist":filters.core==="public_terms_candidate"?"WoolRadar strict mainstream API public-terms shortlist — NOT account eligibility":"WoolRadar public-source shortlist","As of "+new Date(now).toISOString()+" · "+line(snapshotMode),"Public terms only; these entries have not been claimed or confirmed usable. No cash/guaranteed funding or individual eligibility implied. Verify terms before acting; do not submit an application, sign up or pay from this list automatically.","Nominal amounts have unlike time bases; never add or annualize them. Only filtered recent official records with reviewed nominal value >= US$100. "+picked.length+" record(s)."];
    if(matched.length>picked.length)header.push((matched.length-picked.length)+" of "+matched.length+" matching record(s) omitted by the narrower public export rules; see the filtered list for history and evidence requiring further review. / 部分筛选记录不符合公开导出条件。");
    if(coreReviewExport)header.push("Review queue / exclusion evidence only; these rows do NOT satisfy the strict core conditions. Do not treat as application recommendations.");
    for(const [i,o] of picked.entries()){
      header.push("",(i+1)+". "+line(o.provider)+" — "+line(o.name),"   Benefit: "+line(o.amount),"   Value: "+valueLabel(o),"   Type: "+CATEGORY[o.category],"   Route: "+claimLabel(o),"   Deadline: "+expiryLabel(o),"   Evidence date: "+line(o.evidence_date),"   Source: "+o.evidence_url);
      if(periods instanceof Map)header.push("   "+periodLabel(o,now,periods));
      if(applicants instanceof Map)header.push("   "+applicantLabel(o,now,applicants));
      if(regions instanceof Map){const review=regionInfo(o,now,regions);if(review){header.push("   "+regionLabel(review));if(review.source_url)header.push("   Region source: "+review.source_url);}}
      if(cores instanceof Map){const core=coreInfo(o,now,cores);if(core){header.push("   "+coreLabel(core));for(const d of CORE_DIMS){const c=core.checks[d];if(c)header.push("   Core "+CORE_NAMES[d]+": "+c.state+" · "+line(c.reason)+(c.source?" · "+c.source:""));}if(core.upstream_source)header.push("   Upstream source: "+core.upstream_source);}}
      const pr=protocolInfo(o,now,protocols);if(pr)header.push("   "+protocolLabel(pr),"   Protocol source: "+pr.source_url);
      if(o.deadline_source&&o.deadline_source!==o.evidence_url&&cleanURL(o.deadline_source))header.push("   Deadline source: "+o.deadline_source);
      header.push("   Conditions: "+line(o.notes),"   Status: official terms read; account not verified.");
    }
    return {count:picked.length,text:header.join("\n")};
  }
  // Timestamp alone is not a content change. A readonly textarea's value
  // assignment can reset a user's selection while they are copying evidence.
  function shortlistContentStamp(text){
    return text.replace(/(^[^\n]*\nAs of )\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z( · )/, "$1$2");
  }
  function makeCard(doc,o,compact=false){
    const el=doc.createElement("article");el.className="offer";
    const h=doc.createElement("h2"),badge=doc.createElement("span");badge.className="badge";h.append(doc.createTextNode(o.name+" "),badge);el.append(h);
    const p=(cls,text,parent=el)=>{const n=doc.createElement("p");n.className=cls;n.textContent=text;parent.append(n);return n;};
    p("meta",o.provider+" · "+o.amount+" · "+CATEGORY[o.category]);
    p("meta nominal-value",valueLabel(o));
    const period=p("meta value-period","");
    p("meta claim-requirements",claimLabel(o));
    p("source-type","Source: "+SOURCES[o.source_type]+" · Evidence date: "+(o.evidence_date??"unknown")+" · "+ACCESS[o.source_access]);
    const exp=p("expiry","Expiry: "+expiryLabel(o));
    if(o.deadline_source){const a=doc.createElement("a");a.href=o.deadline_source;a.setAttribute("data-focus-role","deadline");a.textContent=" official deadline source";exp.append(a);}
    const applicant=p("meta applicant-route","");
    const region=p("meta region-constraint","");
    const core=p("meta core-review","");
    const protocol=p("meta protocol-docs","");
    const age=p("meta evidence-age","");
    const reason=p("meta derived-reason","");
    const details=doc.createElement("details");details.className="offer-details";details.open=!compact;
    const summary=doc.createElement("summary");summary.setAttribute("data-focus-role","summary");summary.textContent="Full evidence, limitations and source / 完整证据与限制（申请前必读）";details.append(summary);
    p("evidence","Evidence: "+o.evidence,details);
    const notes=p("meta",o.notes+" ",details);const a=doc.createElement("a");a.href=o.evidence_url;a.setAttribute("data-focus-role","reference");a.textContent="source / reference";notes.append(a);
    const coreEvidence=doc.createElement("div");coreEvidence.className="meta core-evidence";coreEvidence.hidden=true;details.append(coreEvidence);el.append(details);
    return {o,el,badge,reason,age,applicant,region,core,coreEvidence,coreEvidenceStamp:null,protocol,period,details,summary};
  }
  function showCoreEvidence(doc,item,ci){
    // Current reviewed dimensions only. Stale, edited or unvalidated snapshots
    // must not retain old links. Avoid replacing focused links on timer refresh.
    const checks=ci&&ci.reviewed_on?ci.checks:{};
    const stamp=JSON.stringify([ci?.reviewed_on??null,ci?.upstream_source??null,checks]);
    if(item.coreEvidenceStamp===stamp)return;
    item.coreEvidenceStamp=stamp;
    const box=item.coreEvidence;box.replaceChildren();box.hidden=!Object.keys(checks).length;
    if(box.hidden)return;
    const heading=doc.createElement("p");heading.textContent="Core API review evidence / 御三家筛查逐项证据："+ci.reviewed_on+" UTC";
    box.append(heading);
    const ul=doc.createElement("ul");
    for(const d of CORE_DIMS){
      const c=checks[d];if(!c)continue;
      const li=doc.createElement("li");
      li.textContent=CORE_NAMES[d]+" — "+({supported:"Public terms support / 条款支持",excluded:"Documented mismatch / 不符合",unverified:"Unverified / 待核"}[c.state])+": "+c.reason+" ";
      if(c.source&&coreSource(c.source,CORE_PROVIDER_HOSTS[item.o.provider])){const a=doc.createElement("a");a.href=c.source;a.setAttribute("data-focus-role","core-"+d);a.textContent="Review source / 核查来源";li.append(a);}
      ul.append(li);
    }
    box.append(ul);
    if(ci.upstream_source&&coreSource(ci.upstream_source,CORE_VENDOR_HOSTS[ci.vendor])){const a=doc.createElement("a");a.href=ci.upstream_source;a.setAttribute("data-focus-role","upstream");a.textContent="Upstream documentation / 原厂文档";box.append(a);}
  }
  // Routine focus/timer refreshes must not replace an unchanged evidence link.
  // Rebuild only when its reviewed label, URL or visibility actually changes.
  function showEvidenceLink(doc,item,kind,label,url,linkLabel,className){
    const box=item[kind],stamp=JSON.stringify([label,url,linkLabel,className]);
    const stampKey=kind+"Stamp";
    if(item[stampKey]===stamp)return;
    item[stampKey]=stamp;
    box.replaceChildren();
    box.hidden=label===null;
    box.className=className;
    box.textContent=label===null?"":label+(url?" ":"");
    if(label!==null&&url){const a=doc.createElement("a");a.href=url;a.setAttribute("data-focus-role",kind);a.textContent=linkLabel;box.append(a);}
  }
  async function mount(win){
    const doc=win.document,list=doc.getElementById("offers"),source=doc.getElementById("source-status"),controls=doc.getElementById("filters"),count=doc.getElementById("result-count"),initial=doc.getElementById("snapshot");
    if(!list||!source||!controls||!count||!initial)return;
    let data;try{data=JSON.parse(initial.textContent);}catch{return;}
    if(!validate(data,win.Date.now()))return;
    const originals=data.offers,baselineDate=data.generated_at;
    let applicants=new Map();const applicantSnapshot=doc.getElementById("applicant-snapshot");
    if(applicantSnapshot)try{applicants=applicantIndex(JSON.parse(applicantSnapshot.textContent),originals);}catch{}
    let protocols=new Map();const protocolSnapshot=doc.getElementById("protocol-snapshot");
    if(protocolSnapshot)try{protocols=protocolIndex(JSON.parse(protocolSnapshot.textContent),originals);}catch{}
    let periods=new Map();const periodSnapshot=doc.getElementById("period-snapshot");
    if(periodSnapshot)try{periods=periodIndex(JSON.parse(periodSnapshot.textContent),originals);}catch{}
    let regions=new Map();const regionSnapshot=doc.getElementById("region-snapshot");
    if(regionSnapshot)try{regions=regionIndex(JSON.parse(regionSnapshot.textContent),originals);}catch{}
    let cores=new Map();const coreSnapshot=doc.getElementById("core-snapshot"),coreSummary=doc.getElementById("core-summary");
    if(coreSnapshot)try{cores=coreIndex(JSON.parse(coreSnapshot.textContent),originals);}catch{}
    let records=[],timer,compact=false,observed=win.Date.now(),snapshotMode="historical snapshot dated "+baselineDate;
    const shortlist=doc.getElementById("shortlist"),prepare=doc.getElementById("prepare-shortlist"),shortResult=doc.getElementById("shortlist-result"),shortCount=doc.getElementById("shortlist-count"),shortText=doc.getElementById("shortlist-text");
    const canShortlist=!!(shortlist&&prepare&&shortResult&&shortCount&&shortText);let showShortlist=false,shortlistStamp=null;
    const compactToggle=doc.getElementById("compact-toggle"),compactStatus=doc.getElementById("compact-status");
    const fields=["q","status","source","access","category","expiry","freshness","value","basis","period","route","card","applicant","protocol","region","core","sort"].map(k=>[k,doc.getElementById("filter-"+k)]).filter(([,el])=>!!el);
    const readFilters=()=>Object.fromEntries(fields.map(([k,el])=>[k,el.value]));
    const preset=win.location?presetFromSearch(win.location.search):null;
    const presetStatus=doc.getElementById("preset-status");
    // Old/incomplete HTML must never silently apply only part of a preset.
    const fieldMap=new Map(fields);
    const supportsPreset=f=>(!f.core||!!coreSnapshot)&&Object.entries(f).every(([k,v])=>{const field=fieldMap.get(k);return !!field&&(!field.options||Array.from(field.options).some(o=>o.value===v));});
    const activePreset=preset&&supportsPreset(preset.filters)?preset:null;
    let blockedCorePreset=!!(preset?.filters.core&&!activePreset);
    const countLinks=Object.entries(PRESETS).map(([id,p])=>[id,doc.getElementById("view-count-"+id),supportsPreset({...PRESET_COMMON,...p.filters})]).filter(([,el,ok])=>!!el&&ok);
    if(blockedCorePreset&&presetStatus)presetStatus.textContent="Strict API view unavailable in this cached page / 严格筛查不可用。Reset to see broad history; not an eligible shortlist.";
    if(activePreset){
      for(const [k,v] of Object.entries(activePreset.filters))fieldMap.get(k).value=v;
      if(presetStatus)presetStatus.textContent="Quick view loaded: "+activePreset.label+". Public terms only; filters remain editable.";
    }
    const initialPresetFilters=activePreset?readFilters():null;
    let presetDetached=false;
    function clearPresetURL(){
      if(presetStatus)presetStatus.textContent="";
      if(!preset||!win.history||!win.location)return;
      try{const u=new URL(win.location.href);u.searchParams.delete("view");win.history.replaceState(null,"",u.pathname+u.search+u.hash);}catch{}
    }
    function refresh(){
      if(timer!==undefined)win.clearTimeout(timer);
      observed=Math.max(observed,win.Date.now());let visible=0,wait=60000;
      const f=readFilters();
      const sorted=[...records].sort((a,b)=>compareOffers(a.o,b.o,f.sort,observed));
      if(sorted.some((x,i)=>x!==records[i])){
        // A deadline can reorder the catalogue while a reader is focused on
        // another card. Keep that card attached; moving it can blur its link.
        const active=doc.activeElement;
        const pivot=active?sorted.findIndex(x=>!x.el.hidden&&typeof x.el.contains==="function"&&x.el.contains(active)):-1;
        if(pivot<0)list.replaceChildren(...sorted.map(x=>x.el));
        else{
          let next=sorted[pivot].el;
          for(let i=pivot-1;i>=0;i--){const el=sorted[i].el;if(el.nextSibling!==next)list.insertBefore(el,next);next=el;}
          let prev=sorted[pivot].el;
          for(let i=pivot+1;i<sorted.length;i++){const el=sorted[i].el;if(prev.nextSibling!==el)list.insertBefore(el,prev.nextSibling);prev=el;}
        }
        records=sorted;
      }
      for(const item of records){
        const state=effective(item.o,observed);
        item.badge.className="badge "+state.status;item.badge.textContent=state.label;item.reason.textContent=state.reason;
        const fresh=freshness(item.o,state,observed);item.age.textContent=fresh.label;item.age.className="meta evidence-age "+(fresh.kind==="recheck"?"needs-recheck":"");
        item.period.textContent=periodLabel(item.o,observed,periods);
        item.applicant.textContent=applicantLabel(item.o,observed,applicants);
        const reg=regionInfo(item.o,observed,regions);
        showEvidenceLink(doc,item,"region",regionSnapshot&&reg?regionLabel(reg):null,regionSnapshot&&reg?reg.source_url??null:null,"Official region source","meta region-constraint "+(reg&&reg.kind!=="unreviewed"?"needs-recheck":""));
        const ci=coreInfo(item.o,observed,cores);item.core.hidden=!coreSnapshot||!ci;item.core.textContent=coreSnapshot&&ci?coreLabel(ci):"";showCoreEvidence(doc,item,coreSnapshot?ci:null);
        const pr=protocolInfo(item.o,observed,protocols);
        showEvidenceLink(doc,item,"protocol",pr?protocolLabel(pr):null,pr?.source_url??null,"official API documentation","meta protocol-docs");
        item.el.hidden=blockedCorePreset||!matches(item.o,state,f,observed,applicants,protocols,periods,regions,cores);if(!item.el.hidden)visible++;
        if(Number.isFinite(state.end)&&state.end>observed)wait=Math.min(wait,state.end-observed);
      }
      if(coreSummary&&coreSnapshot){const c={public_terms_candidate:0,unverified:0,excluded:0};for(const x of records){const i=coreInfo(x.o,observed,cores);if(i)c[i.screen]++;}coreSummary.textContent="Core API / 御三家严格筛查（与当前其它筛选无关）: "+c.public_terms_candidate+" public terms candidates / 条款候选 · "+c.unverified+" evidence incomplete / 待核 · "+c.excluded+" documented mismatches / 不符合. Personal/no company/no passport, mainland access, genuine upstream and USD100+ general API must all be evidenced; no account or award confirmation.";}
      // Keep the role=status live region quiet on unchanged focus/timer refreshes.
      // Compose the complete message before touching the DOM, including strict-view warnings.
      let resultLabel=visible+" of "+records.length+" records · Filtered records remain in history.";
      if(blockedCorePreset)resultLabel+=" Strict review unavailable / 严格筛查不可用。";
      else if(f.core==="public_terms_candidate"&&visible===0)resultLabel+=" No matching strict terms candidate / 当前筛选暂无符合严格条款的机会。";
      if(count.textContent!==resultLabel)count.textContent=resultLabel;
      if(countLinks.length){
        const counts=presetCounts(records.map(x=>x.o),observed,applicants,protocols,periods,regions,cores);
        for(const [id,el] of countLinks){const label="("+counts[id]+")";if(el.textContent!==label)el.textContent=label;el.hidden=false;}
      }
      if(canShortlist&&showShortlist){
        const out=blockedCorePreset?{count:0,text:"Strict API view unavailable; no shortlist. Reset explicitly to browse historical records."}:publicShortlist(records.map(x=>x.o),f,observed,snapshotMode,applicants,protocols,periods,regionSnapshot?regions:undefined,coreSnapshot?cores:undefined);
        let countLabel=blockedCorePreset?"Strict API view unavailable; no shortlist.":out.count+(f.core==="unverified"||f.core==="excluded"?" public review record(s) · not candidates.":" public shortlist record(s) · not claimed.");
        if(!blockedCorePreset&&visible>out.count)countLabel+=" "+(visible-out.count)+" of "+visible+" matching record(s) omitted by public export rules.";
        if(shortCount.textContent!==countLabel)shortCount.textContent=countLabel;
        const stamp=shortlistContentStamp(out.text);
        if(shortlistStamp!==stamp){shortlistStamp=stamp;if(shortText.value!==out.text)shortText.value=out.text;}
      }
      timer=win.setTimeout(refresh,Math.max(1,wait));
    }
    function render(newData){
      records=[...newData.offers].map(o=>makeCard(doc,o,compact));
      list.replaceChildren(...records.map(x=>x.el));refresh();
    }
    if(compactToggle&&compactStatus){
      compactToggle.hidden=false;compactToggle.setAttribute("aria-pressed","false");
      compactToggle.addEventListener("click",()=>{
        compact=!compact;
        for(const item of records)item.details.open=!compact;
        compactToggle.setAttribute("aria-pressed",String(compact));
        compactStatus.textContent=compact?"Compact scan enabled. Expand each offer and read full conditions before applying. / 紧凑浏览，申请前请展开核对完整条件。":"Full details shown by default; individual sections remain collapsible. / 完整说明默认展开。";
      });
    }
    controls.hidden=false;
    if(canShortlist){
      shortlist.hidden=false;shortResult.hidden=true;
      prepare.addEventListener("click",()=>{showShortlist=!showShortlist;shortResult.hidden=!showShortlist;prepare.setAttribute("aria-expanded",String(showShortlist));if(showShortlist){shortlistStamp=null;refresh();}});
    }
    for(const [id,field] of fields)field.addEventListener(id==="q"?"input":"change",()=>{
      // The fixed URL represents the preset, not manually customized filters.
      // Never put free text or custom filter values in the address bar.
      if(initialPresetFilters&&!presetDetached&&field.value!==initialPresetFilters[id]){
        presetDetached=true;clearPresetURL();
        if(presetStatus)presetStatus.textContent="Custom filters / 自定义筛选。The current selection is not encoded in a shareable URL; use the copyable shortlist for these results.";
      }
      refresh();
    });
    doc.getElementById("reset-filters").addEventListener("click",()=>{for(const [,field] of fields)field.value="";blockedCorePreset=false;presetDetached=true;clearPresetURL();refresh();});
    win.addEventListener("focus",refresh);doc.addEventListener("visibilitychange",refresh);
    const saved=new Map(originals.map(o=>[key(o),o]));
    source.textContent="Local historical snapshot dated "+baselineDate+"; current availability not checked.";render(data);
    try{
      const r=await win.fetch("offers.json",{cache:"no-store",redirect:"error"});if(!r.ok)throw Error("HTTP "+r.status);
      const latest=await r.json();if(!validate(latest,win.Date.now(),baselineDate))throw Error("Schema or date mismatch");
      const incoming=new Map(latest.offers.map(o=>[key(o),o]));
      for(const [k,o] of saved){const next=incoming.get(k);if(!next||(o.status==="dead"&&next.status!=="dead")||(o.deadline_at&&next.deadline_at!==o.deadline_at)||(!o.deadline_at&&o.expires_at&&(deadline(next)===null||deadline(next)>deadline(o))))throw Error("History or deadline changed");}
      snapshotMode="fetched public catalogue dated "+latest.generated_at;source.textContent="Fetched records dated "+latest.generated_at+"; no new account check.";
      // The local snapshot is already interactive while the network is pending.
      // Keep its live cards (focus and individually collapsed details) when the
      // validated fetched records are identical; refresh provenance and time.
      if(JSON.stringify(latest.offers)===JSON.stringify(originals))refresh();
      else {
        // A newer public catalogue can update or add a record while someone
        // reads the embedded snapshot. The history check above guarantees
        // every old identity still exists. Keep unaffected card nodes intact.
        const nextRecords=[];
        let restore=null;
        const focused=doc.activeElement;
        for(const item of records){
          const next=incoming.get(key(item.o));
          if(JSON.stringify(item.o)===JSON.stringify(next)){nextRecords.push(item);continue;}
          const updated=makeCard(doc,next,compact);
          updated.details.open=item.details.open;
          if(focused&&typeof item.el.contains==="function"&&item.el.contains(focused)){
            // Remember the logical control, not its DOM position. A revised
            // source can point elsewhere; never move focus onto a new URL.
            restore={item:updated,role:focused.getAttribute?.("data-focus-role"),href:focused.href??null};
          }
          list.replaceChild(updated.el,item.el);
          nextRecords.push(updated);
        }
        for(const offer of latest.offers)if(!saved.has(key(offer))){
          const item=makeCard(doc,offer,compact);list.append(item.el);nextRecords.push(item);
        }
        records=nextRecords;
        refresh();
        if(restore){
          const {item,role,href}=restore;
          let target=item.el.hidden?doc.getElementById("filter-q"):item.summary;
          if(!item.el.hidden&&role&&typeof item.el.querySelectorAll==="function"){
            const matches=[...item.el.querySelectorAll("[data-focus-role]")].filter(n=>
              n.getAttribute("data-focus-role")===role&&(n.href??null)===href
              &&!n.closest?.("[hidden]")&&(item.details.open||!item.details.contains(n)||n===item.summary));
            if(matches.length===1)target=matches[0];
          }
          // A neutral summary or search field is preferable to a changed
          // destination, disappearing result, or focus reverting to body.
          target?.focus?.();
        }
      }
    }catch{snapshotMode="historical snapshot "+baselineDate+" (fetch or validation failed)";source.textContent="Historical snapshot dated "+baselineDate+"; fetch or validation failed. Current availability not checked.";refresh();}
  }
  const api={isDate,isInstant,validate,effective,freshness,matches,knownValue,valueLabel,claimLabel,applicantIndex,applicantInfo,applicantLabel,protocolIndex,protocolInfo,protocolLabel,periodIndex,periodInfo,periodLabel,regionIndex,regionInfo,regionLabel,coreIndex,coreInfo,coreLabel,presetFromSearch,presetCounts,publicShortlist,compareOffers,expiryLabel,deadline,mount};
  if(typeof module==="object"&&module.exports)module.exports=api;
  else if(root&&root.document){root.WoolOfferStatus=api;mount(root);}
})(typeof window!=="undefined"?window:globalThis);
