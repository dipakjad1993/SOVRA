// SOVRA app JS. All UI text is escaped; no browser dialogs, no emoji-as-icons.
// ---- theme + density (token-driven, persisted on every page) ----
const themeBtn = document.getElementById('themeBtn');
const metaTheme = document.getElementById('metaTheme');
const densityBtn = document.getElementById('densityBtn');
function store(key, value){ try{ localStorage.setItem(key, value); }catch(e){} }
function read(key){ try{ return localStorage.getItem(key); }catch(e){ return null; } }
function applyTheme(t, animate){
  if(animate){ document.body.classList.add('theme-anim'); setTimeout(()=>document.body.classList.remove('theme-anim'), 450); }
  const light = (t==='light');
  document.body.classList.toggle('light', light);
  document.body.setAttribute('data-theme', light ? 'light' : 'dark');
  document.documentElement.style.colorScheme = light ? 'light' : 'dark';
  if(metaTheme) metaTheme.setAttribute('content', light ? '#F3EDF7' : '#141218');
  if(themeBtn) themeBtn.textContent = light ? 'Light' : 'Dark';
}
let savedTheme = read('sovra-theme');
if(!savedTheme && window.matchMedia){ savedTheme = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'; }
applyTheme(savedTheme||'dark', false);
if(themeBtn) themeBtn.onclick = () => {
  const next = document.body.classList.contains('light') ? 'dark':'light';
  store('sovra-theme', next);
  applyTheme(next, true);
  announce(next==='light' ? 'Light mode applied.' : 'Dark mode applied.');
};
function applyDensity(d){
  document.body.classList.toggle('dense', d==='compact');
  if(densityBtn) densityBtn.textContent = d==='compact' ? 'Comfortable' : 'Compact';
}
applyDensity(read('sovra-density')||'comfortable');
if(densityBtn) densityBtn.onclick = () => {
  const next = document.body.classList.contains('dense') ? 'comfortable':'compact';
  store('sovra-density', next); applyDensity(next);
  announce(next==='compact' ? 'Compact density applied.' : 'Comfortable density applied.');
};

// ---- toasts / assertive announcements ----
function esc(s){ const d=document.createElement('div'); d.textContent=String(s==null?'':s); return d.innerHTML; }
function announce(msg){
  const a=document.getElementById('alerts'); if(a) a.textContent=msg;
}
function toast(msg, kind, action){
  const box=document.getElementById('toasts'); if(!box) return;
  const el=document.createElement('div');
  el.className='toast'+(kind==='ok'?' ok':kind==='bad'?' bad':'');
  el.appendChild(document.createTextNode(msg));
  if(action && action.label){
    const b=document.createElement('button'); b.type='button'; b.textContent=action.label;
    b.onclick=()=>{ action.run(); el.remove(); };
    const wrap=document.createElement('div'); wrap.className='toast-actions'; wrap.appendChild(b);
    el.appendChild(wrap);
  }
  box.appendChild(el);
  const life = action ? 10000 : 4200;
  setTimeout(()=>{ el.style.opacity='0'; setTimeout(()=>el.remove(),400); }, life);
  return el;
}
function corr(){ return 'SOV-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,8); }

// ---- nav: aria-current on the active route ----
(function(){
  const path=location.pathname;
  document.querySelectorAll('#mainNav a').forEach(a=>{
    const href=a.getAttribute('href');
    const active = href==='/' ? path==='/' : path===href || path.startsWith(href+'/');
    if(active){ a.setAttribute('aria-current','page'); a.classList.add('on'); }
  });
})();

// ---- glossary + table enhancement (shared by fetched fragments) ----
function initDefs(root){
  root.querySelectorAll('[data-def]').forEach(el=>{
    if(!el.classList.contains('def')) el.classList.add('def');
    if(!el.hasAttribute('tabindex')) el.setAttribute('tabindex','0');
  });
}
function enhanceTables(root){
  root.querySelectorAll('table').forEach(tbl=>{
    if(tbl.dataset.enh==='1') return;
    tbl.dataset.enh='1';
    tbl.querySelectorAll('thead th').forEach(th=>{ if(!th.hasAttribute('scope')) th.setAttribute('scope','col'); });
    if(!tbl.closest('.table-scroll')){
      const wrap=document.createElement('div'); wrap.className='table-scroll';
      tbl.parentNode.insertBefore(wrap, tbl); wrap.appendChild(tbl);
    }
    const wrap=tbl.closest('.table-scroll');
    const bar=document.createElement('div'); bar.className='tbl-bar';
    const tbody=tbl.tBodies[0];
    const rows=tbody ? Array.from(tbody.rows) : [];
    const key='sovra:view:'+location.pathname+':'+(tbl.closest('section')?.id || tbl.id || Array.from(document.querySelectorAll('table')).indexOf(tbl));
    let saved={}; try{ saved=JSON.parse(read(key)||'{}')||{}; }catch(e){ saved={}; }
    const csv=document.createElement('button'); csv.type='button'; csv.textContent='Download this table (CSV)';
    const filter=document.createElement('input'); filter.type='search'; filter.className='tbl-filter';
    filter.placeholder='Filter rows...'; filter.setAttribute('aria-label','Filter rows in this table');
    const cols=document.createElement('button'); cols.type='button'; cols.textContent='Columns';
    const colBox=document.createElement('div'); colBox.className='col-pop'; colBox.hidden=true;
    const count=document.createElement('span'); count.className='tbl-count';
    count.textContent=rows.length+' rows';
    bar.append(csv, filter, cols, colBox, count);
    const more=document.createElement('button'); more.type='button';
    if(rows.length>120){
      rows.forEach((r,i)=>{ if(i>=120) r.classList.add('row-page-hidden'); });
      more.textContent='Show all '+rows.length+' rows';
      more.onclick=()=>{ rows.forEach(r=>r.classList.remove('row-page-hidden')); more.remove();
        if(filter.oninput) filter.oninput(); };
      bar.appendChild(more);
    }
    wrap.parentNode.insertBefore(bar, wrap);
    csv.onclick=()=>{
      const ths=Array.from(tbl.querySelectorAll('thead th')).map(th=>th.textContent.trim().replace(/\s+/g,' '));
      const lines=[ths.join(',')];
      rows.forEach(r=>lines.push(Array.from(r.cells).map(c=>'"'+c.textContent.trim().replace(/"/g,'""').replace(/\s+/g,' ')+'"').join(',')));
      const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/csv'}));
      a.download='sovra-table.csv'; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href), 1000);
    };
    const save=()=>store(key, JSON.stringify(saved));
    const num=v=>{ const n=parseFloat(String(v).replace(/[^\d.\-]/g,'')); return isNaN(n)?null:n; };
    const applySort=(idx, dir)=>{
      const ths=tbl.querySelectorAll('thead th');
      ths.forEach((x,i)=>{ x.setAttribute('aria-sort', i===idx?dir:'none');
        const s=x.querySelector('.sort-ind'); if(s) s.textContent=i===idx?(dir==='ascending'?' ^':' v'):' ^v'; });
      rows.sort((a,b)=>{
        const av=a.cells[idx]?a.cells[idx].textContent.trim():'';
        const bv=b.cells[idx]?b.cells[idx].textContent.trim():'';
        const an=num(av), bn=num(bv);
        const r=(an!==null&&bn!==null)?an-bn:av.localeCompare(bv,undefined,{numeric:true});
        return dir==='ascending'?r:-r;
      });
      rows.forEach(r=>tbody.appendChild(r));
      saved.sort={idx,dir}; save();
    };
    tbl.querySelectorAll('thead th').forEach((th,idx)=>{
      th.setAttribute('aria-sort','none');
      const ind=document.createElement('span'); ind.className='sort-ind';
      ind.setAttribute('aria-hidden','true'); ind.textContent=' ^v'; th.appendChild(ind);
      th.onclick=()=>applySort(idx, th.getAttribute('aria-sort')==='ascending'?'descending':'ascending');
    });
    if(saved.sort && typeof saved.sort.idx==='number' && tbl.tHead && tbl.tHead.rows[0].cells[saved.sort.idx])
      applySort(saved.sort.idx, saved.sort.dir||'ascending');
    // column visibility  -  saved per table/view
    const ths=tbl.tHead?Array.from(tbl.tHead.rows[0].cells):[];
    const hidden=new Set(saved.hidden||[]);
    const applyCols=()=>{
      rows.forEach(r=>Array.from(r.cells).forEach((c,i)=>c.classList.toggle('col-hidden',hidden.has(i))));
      ths.forEach((th,i)=>th.classList.toggle('col-hidden',hidden.has(i)));
      saved.hidden=Array.from(hidden); save();
    };
    ths.forEach((th,i)=>{
      const lab=document.createElement('label'); lab.className='col-opt';
      const cb=document.createElement('input'); cb.type='checkbox'; cb.checked=!hidden.has(i);
      cb.onchange=()=>{ if(cb.checked) hidden.delete(i); else hidden.add(i); applyCols(); };
      lab.append(cb, document.createTextNode(' '+th.textContent.trim().replace(/\s+/g,' ')));
      colBox.appendChild(lab);
    });
    cols.onclick=()=>{ colBox.hidden=!colBox.hidden; };
    applyCols();
    // text filter
    filter.value=saved.filter||'';
    const applyFilter=()=>{
      const q=filter.value.toLowerCase().trim();
      rows.forEach(r=>{
        const hit=!q || r.textContent.toLowerCase().includes(q);
        const paged=r.classList.contains('row-page-hidden');
        r.classList.toggle('row-hidden', !hit || paged);
      });
      count.textContent=rows.filter(r=>!r.classList.contains('row-hidden')).length+' of '+rows.length+' rows';
      saved.filter=filter.value; save();
    };
    filter.oninput=applyFilter;
    applyFilter();
    // copy row on click (ignore links/buttons)
    tbody.onclick=e=>{
      if(e.target.closest('a,button')) return;
      const row=e.target.closest('tr'); if(!row) return;
      const text=Array.from(row.cells).map(c=>c.textContent.trim().replace(/\s+/g,' ')).join('\t');
      if(navigator.clipboard) navigator.clipboard.writeText(text).then(()=>toast('Row copied to clipboard.','ok')).catch(()=>{});
    };
  });
}
function loadLazySections(root){
  const sections=root.querySelectorAll('.lazy-engine[data-src]');
  if(!sections.length) return;
  if(!('IntersectionObserver' in window)){
    sections.forEach(loadLazySection); return;
  }
  const io=new IntersectionObserver(entries=>{
    entries.forEach(e=>{
      if(e.isIntersecting){ loadLazySection(e.target); io.unobserve(e.target); }
    });
  }, {rootMargin:'300px'});
  sections.forEach(s=>io.observe(s));
}
async function loadLazySection(sec){
  const url=sec.getAttribute('data-src'); if(!url) return;
  sec.removeAttribute('data-src');
  try{
    const html=await fetchFragment(url,2);
    sec.innerHTML=(/Job not found/i.test(html) ? '<p class="muted">Section unavailable.</p>' : html);
    enhance(sec);
  }catch(err){
    sec.innerHTML='<div class="err-state"><h3>Could not load this engine</h3><p>Correlation ID: '+esc(corr())+
      '</p><button type="button" class="m3-btn" onclick="location.reload()">Retry</button></div>';
  }
}
function initReportControls(root){
  const role = root.querySelector('#roleView');
  const blocks = root.querySelectorAll('[data-role]');
  function applyRole(v){
    blocks.forEach(b=>{
      const roles=(b.getAttribute('data-role')||'').split(/\s+/);
      b.style.display = roles.includes(v) ? '' : 'none';
    });
    try{ localStorage.setItem('sovra-report-role', v); }catch(e){}
  }
  if(role){
    const fromUrl = new URLSearchParams(location.search).get('view');
    const saved = (()=>{ try{return localStorage.getItem('sovra-report-role')||'exec';}catch(e){return 'exec';}})();
    const pick = ['exec','operator','analyst'].includes(fromUrl) ? fromUrl : (['exec','operator','analyst'].includes(saved)?saved:'exec');
    role.value = pick;
    applyRole(role.value);
    role.onchange=()=>{ applyRole(role.value); toast('View switched to '+role.options[role.selectedIndex].text+'.','ok'); };
  }
  const saveView=root.querySelector('#saveViewBtn');
  if(saveView) saveView.onclick=()=>{
    const state={role: role?role.value:'exec', job: (root.querySelector('#reportRoot')||{}).dataset?.job || lastJob, at:new Date().toISOString()};
    try{ localStorage.setItem('sovra-saved-view', JSON.stringify(state)); }catch(e){}
    try{ const u=new URL(location.href); u.searchParams.set('view', state.role); history.replaceState(history.state,'',u); }catch(e){}
    toast('View saved. Link/state updated.','ok');
  };
  const copyExec=root.querySelector('#copyExecSummary');
  if(copyExec) copyExec.onclick=()=>{
    const t=(root.querySelector('#execSummaryText')||{}).textContent||'';
    if(navigator.clipboard) navigator.clipboard.writeText(t).then(()=>toast('Executive summary copied.','ok'));
  };
  function rowsToCsv(rows){
    return rows.map(r=>r.map(c=>'"'+String(c??'').replace(/"/g,'""').replace(/\s+/g,' ').trim()+'"').join(',')).join('\n');
  }
  function downloadCsv(name, rows){
    const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([rowsToCsv(rows)],{type:'text/csv'}));
    a.download=name; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  const actionTable=root.querySelector('#actionTable');
  function actionRows(){
    if(!actionTable) return [];
    const out=[['ID','Severity','Action','Evidence','Owner','Impact','Status']];
    actionTable.querySelectorAll('tbody tr').forEach(tr=>{
      const tds=Array.from(tr.querySelectorAll('td')); if(tds.length<6) return;
      const action=tds[2].innerText.split('\n')[0].trim();
      const evidence=(tds[2].innerText.split('\n').slice(1).join(' ')||'').trim();
      out.push([tds[0].innerText.trim(),tds[1].innerText.trim(),action,evidence,tds[3].innerText.trim(),tds[4].innerText.trim(),tds[5].innerText.trim()]);
    });
    return out;
  }
  const expCsv=root.querySelector('#exportActionsCsv');
  if(expCsv) expCsv.onclick=()=>{ downloadCsv('sovra-action-center.csv', actionRows()); toast('Action Center CSV exported.','ok'); };
  const expJira=root.querySelector('#exportActionsJira');
  if(expJira) expJira.onclick=()=>{
    const rows=[['Summary','Description','Priority','Issue Type','Labels','Reporter']];
    actionRows().slice(1).forEach(r=>rows.push([r[2], `Evidence: ${r[3]}\nOwner: ${r[4]}\nImpact: ${r[5]}\nStatus: ${r[6]}`, r[1], 'Task', 'sovra;geo;ai-visibility', 'sovra']));
    downloadCsv('sovra-jira-import.csv', rows); toast('Jira CSV exported.','ok');
  };
  root.querySelectorAll('[data-copy-action]').forEach(btn=>{
    btn.onclick=()=>{
      const tr=btn.closest('tr'); const txt=tr?tr.innerText.replace(/\s+/g,' ').trim():'';
      if(navigator.clipboard) navigator.clipboard.writeText(txt).then(()=>toast('Action copied.','ok'));
    };
  });
  const copyLink=root.querySelector('[data-copy-link]');
  if(copyLink) copyLink.onclick=()=>{
    const url=location.origin + (lastJob?('/jobs/'+encodeURIComponent(lastJob)) : location.pathname);
    if(navigator.clipboard) navigator.clipboard.writeText(url).then(()=>toast('Shareable link copied.','ok'));
  };
}

function enhance(root){ initDefs(root); enhanceTables(root); initReportControls(root); loadLazySections(root); }
enhance(document);

// ---- stepper + URL state ----
let lastJob=null;
const boot = window.__SOVRA_BOOT__ || null;
let booted=false;
function setStep(id,state){
  const el=document.getElementById(id); if(!el) return;
  el.classList.remove('active','done'); if(state) el.classList.add(state);
  el.setAttribute('aria-selected', state==='active'?'true':'false');
}
function pushStep(job, step){
  if(!history.pushState) return;
  const url = job ? ('/jobs/'+encodeURIComponent(job)+(step && step!=='outputs' ? '#'+step : '')) : '/';
  try{ history.pushState({job,step}, '', url); }catch(e){}
}
function goStep(which, push=true){
  const inputs=document.getElementById('page-inputs'), feats=document.getElementById('page-features'), outs=document.getElementById('page-outputs');
  if(!inputs||!feats||!outs) return;
  inputs.classList.remove('active'); feats.classList.remove('active'); outs.classList.remove('active');
  setStep('step1',''); setStep('step2',''); setStep('step3','');
  if(which==='inputs'){ inputs.classList.add('active'); setStep('step1','active'); }
  else if(which==='features'){
    if(!lastJob){ toast('Run an audit first  -  analysis appears here.'); inputs.classList.add('active'); setStep('step1','active'); return; }
    feats.classList.add('active'); setStep('step1','done'); setStep('step2','active'); loadFeatures(lastJob, true);
  } else {
    if(!lastJob){ toast('Run an audit first  -  outputs appear here.'); inputs.classList.add('active'); setStep('step1','active'); return; }
    outs.classList.add('active'); setStep('step1','done'); setStep('step2','done'); setStep('step3','active'); loadOutputs(lastJob, true);
  }
  if(push) pushStep(lastJob, which);
  window.scrollTo({top:0, behavior:'smooth'});
}
window.addEventListener('popstate', e=>{
  const s=(e.state&&e.state.step) || location.hash.replace('#','') || 'inputs';
  const j=(e.state&&e.state.job) || (location.pathname.match(/^\/jobs\/([^/]+)/)||[])[1] || null;
  lastJob=j;
  goStep(s==='analysis'?'features':s==='outputs'?'outputs':'inputs', false);
});

const adv = document.getElementById('advToggle');
if(adv) adv.onclick = () => {
  const p = document.getElementById('advPanel');
  const hidden = p.hasAttribute('hidden');
  if(hidden) p.removeAttribute('hidden'); else p.setAttribute('hidden','');
  adv.setAttribute('aria-expanded', hidden?'true':'false');
};
const profileSwitch=document.getElementById('profileSwitch');
if(profileSwitch) profileSwitch.onchange=()=>{
  const lite=profileSwitch.value==='lite';
  const em=document.querySelector('[name="embedding_model"]');
  const hv=document.querySelector('[name="harvester"]');
  if(em) em.value=lite?'sentence-transformers/all-MiniLM-L6-v2':'nomic-ai/nomic-embed-text-v1.5';
  if(hv) hv.value=lite?'duckduckgo':'multi';
  toast(lite?'LITE profile: MiniLM + DuckDuckGo selected.':'FULL profile: nomic embeddings + multi harvester selected.','ok');
};
function splitList(s){ return String(s==null?'':s).split(/[\n,]/).map(x=>x.trim()).filter(Boolean); }

// ---- Auto-Detect with per-field provenance ----
const probeBtn=document.getElementById('probeBtn');
const probeStatus=document.getElementById('probeStatus');
function setProbeStatus(html, ok){
  if(!probeStatus) return;
  probeStatus.innerHTML=html;
  probeStatus.style.display='block';
  probeStatus.style.color = ok ? 'var(--m3-tertiary)' : 'var(--m3-error)';
}
function fillField(name, value){
  const el=document.querySelector('[name="'+name+'"]');
  if(!el) return false;
  const type=(el.getAttribute('type')||'text').toLowerCase();
  const tag=el.tagName.toUpperCase();
  if(type==='checkbox'){ if(value) el.checked=true; }
  else if(tag==='SELECT'){ if([].slice.call(el.options).some(o=>o.value===String(value))) el.value=String(value); }
  else { el.value = value==null ? '' : String(value); }
  const core=['target_brand','industry_topics','competitor_entities','crawl_depth','locality'];
  if(core.indexOf(name)<0){
    const p=document.getElementById('advPanel');
    if(p){ p.removeAttribute('hidden'); const t=document.getElementById('advToggle'); if(t) t.setAttribute('aria-expanded','true'); }
  }
  el.dispatchEvent(new Event('change',{bubbles:true}));
  return true;
}
const PROV_SOURCE={
  target_brand:'live homepage fetch', industry_topics:'JSON-LD + headings + live search',
  competitor_entities:'on-page comparisons + live search', crawl_depth:'sitemap size + news velocity',
  locality:'geo meta / live search', searxng_base_url:'local service probe', ollama_base_url:'local service probe',
  ollama_model:'local service probe', search_intent:'query-intent model', content_feeds:'robots.txt + sitemap + RSS',
  serp_footprints:'live search results', spacy_model:'local model scan', engine_matrix:'2026 engine registry'
};
function renderProvenance(fields, meta){
  const ul=document.getElementById('probeProv'); if(!ul) return;
  const now=new Date().toISOString().slice(11,16)+' UTC';
  const src={};
  Object.assign(src, PROV_SOURCE);
  if(meta && meta.locality_source==='site') src.locality='geo meta + hreflang on live site';
  ul.innerHTML='';
  const shown=fields.slice(0,14);
  shown.forEach(f=>{
    const li=document.createElement('li');
    const b=document.createElement('b'); b.textContent=f.replace(/_/g,' ');
    const s=document.createElement('span'); s.className='prov-src'; s.textContent='| from '+(src[f]||'live reconnaissance');
    const t=document.createElement('time'); t.textContent=now;
    li.append(b,s,t); ul.appendChild(li);
  });
  if(fields.length>shown.length){ const li=document.createElement('li'); li.textContent='+'+(fields.length-shown.length)+' more fields  -  full detail in report.json'; ul.appendChild(li); }
  ul.hidden=false;
}
async function runProbe(){
  const input=document.querySelector('[name="target_brand"]');
  const value=input?input.value.trim():'';
  if(!value){ setProbeStatus('Enter a brand or URL first.', false); if(input) input.focus(); return; }
  if(probeBtn){ probeBtn.disabled=true; probeBtn.textContent='Deep-researching...'; }
  setProbeStatus('<b>Stage 1/4</b> fetching live homepage + robots / sitemap / about / products...', true);
  const stages=document.getElementById('probeStages');
  if(stages){ stages.style.display='block'; stages.innerHTML='<div class="skel" style="height:14px; margin:4px 0"></div><div class="skel" style="height:14px; margin:4px 0"></div>'; }
  try{
    const resp=await fetch('/api/probe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:value})});
    const d=await resp.json();
    if(stages) stages.style.display='none';
    if(d.error){ setProbeStatus('Detect failed: '+esc(d.error), false); return; }
    const known=['target_brand','industry_topics','competitor_entities','crawl_depth','locality','harvester',
      'prefer_searxng','searxng_base_url','auto_threshold','high_relevance_threshold','search_intent','spacy_model',
      'embedding_model','engine_matrix','entity_weighting','ontology_aliases','query_templates','serp_footprints',
      'content_feeds','corpus_files','corpus_dir','chunk_tokens','chunk_overlap_tokens','target_entity_density',
      'top_k_retrieval','synthetic_query_count','ollama_base_url','ollama_model'];
    const filled=[];
    for(const key of Object.keys(d)){
      if(key.indexOf('_')===0 || known.indexOf(key)<0) continue;
      if(fillField(key,d[key])) filled.push(key);
    }
    const meta=d._meta||{};
    const topics=splitList(d.industry_topics).length, comps=splitList(d.competitor_entities).length;
    [['hsTopics',topics],['hsComps',comps],['hsDepth',d.crawl_depth],['hsLocality',d.locality||'auto']].forEach(([id,v])=>{
      const el=document.getElementById(id); if(el) el.textContent=v||' - ';
    });
    const badge=document.getElementById('fb-brand'); if(badge) badge.classList.add('show');
    let msg='<b>Deep research complete.</b> Brand "'+esc(d.target_brand||value)+'" | '+topics+' live topics | '+comps+
      ' verified competitors (locality '+esc(d.locality||'auto')+'). '+filled.length+' enterprise fields filled from live evidence.';
    if(meta.source_url) msg+=' Source: <a href="'+esc(meta.final_url||meta.source_url)+'" target="_blank" rel="noopener">'+esc(meta.domain||meta.source_url)+'</a>.';
    setProbeStatus(msg,true);
    renderProvenance(meta.fields_filled||filled, meta);
    toast('Deep research filled '+filled.length+' fields with per-field provenance below.','ok');
    announce('Auto-Detect complete. '+filled.length+' fields filled.');
  }catch(err){ setProbeStatus('Detect error: '+esc(err), false); }
  if(probeBtn){ probeBtn.disabled=false; probeBtn.textContent='Auto-Detect Deep Research'; }
}
if(probeBtn) probeBtn.addEventListener('click', runProbe);
const brandInput=document.querySelector('[name="target_brand"]');
if(brandInput) brandInput.addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); runProbe(); } });

// ---- validation: inline errors, no native browser dialogs ----
function clearErrors(form){
  form.querySelectorAll('.field-err').forEach(el=>{ el.hidden=true; el.textContent=''; });
  form.querySelectorAll('.invalid').forEach(el=>{ el.classList.remove('invalid'); el.removeAttribute('aria-invalid'); });
}
function showFieldError(name, msg, focus){
  const el=document.querySelector('[name="'+name+'"]');
  const err=document.getElementById('err-'+name);
  if(err){ err.textContent=msg; err.hidden=false; }
  if(el){ el.classList.add('invalid'); el.setAttribute('aria-invalid','true'); if(focus) el.focus(); }
}
function validate(form){
  clearErrors(form);
  const fd=new FormData(form);
  const checks=[
    ['target_brand', !String(fd.get('target_brand')||'').trim(), 'Enter a brand name or website URL.'],
    ['industry_topics', splitList(fd.get('industry_topics')).length===0, 'Add at least one topic  -  or use Auto-Detect.'],
    ['competitor_entities', splitList(fd.get('competitor_entities')).length===0, 'Add at least one competitor  -  or use Auto-Detect.'],
  ];
  const bad=checks.find(c=>c[1]);
  if(bad){ showFieldError(bad[0], bad[2], true); announce('Validation failed: '+bad[2]); return false; }
  return true;
}

// ---- real progress + incremental log streaming (SSE with polling fallback) ----
let pollTimer=null, tickTimer=null, es=null, logCursor=0, startTs=0;
function fmt(sec){ const m=String(Math.floor(sec/60)).padStart(2,'0'); const s=String(sec%60).padStart(2,'0'); return m+':'+s; }
function logEl(line){
  const span=document.createElement('span');
  const s=String(line);
  if(/error|fail/i.test(s)) span.style.color='var(--m3-error)';
  else if(/complete|verified|done/i.test(s)) span.style.color='var(--m3-tertiary)';
  span.textContent=s;
  return span;
}
function appendLogs(lines){
  if(!lines||!lines.length) return;
  const c=document.getElementById('console'); if(!c) return;
  lines.forEach(line=>{ c.appendChild(logEl(line)); c.appendChild(document.createElement('br')); });
  while(c.childNodes.length>600) c.removeChild(c.firstChild);
  c.scrollTop=c.scrollHeight;
}
function setProgress(p, stage){
  const fill=document.getElementById('barfill'); const pct=document.getElementById('pct');
  const bar=document.getElementById('progbar');
  if(fill) fill.style.width=Math.min(100,Math.max(0,Number(p)||0))+'%';
  if(pct) pct.textContent=(typeof p==='number'?Math.round(p):0)+'%';
  if(bar) bar.setAttribute('aria-valuenow', String(Math.round(Number(p)||0)));
  if(stage){ const el=document.getElementById('stage'); if(el) el.textContent=stage; }
}
function applyStatus(d, jobId){
  if(!d) return;
  if(Array.isArray(d.logs)){
    appendLogs(d.logs);
    logCursor=Number(d.log_count||logCursor+d.logs.length);
  }
  if(typeof d.progress==='number') setProgress(d.progress, d.stage);
  else if(d.stage) setProgress(0, d.stage);
  const status=document.getElementById('status');
  if(d.status==='done'){ finish(jobId); return; }
  if(d.status==='error'||d.status==='cancelled'){
    stopUpdates();
    if(status){ status.innerHTML='<span class="err">'+esc(d.error||'Audit cancelled.')+'</span>'; }
    toast('Audit failed: '+(d.error||'cancelled'),'bad');
    announce('Audit failed. '+(d.error||''));
    const btn=document.getElementById('runBtn'); if(btn) btn.disabled=false;
    return;
  }
  if(status) status.textContent='Running 10-engine audit... ('+(d.progress||0)+'%) | '+esc(d.stage||'working');
}
function stopUpdates(){ if(pollTimer) clearTimeout(pollTimer); if(es){ es.close(); es=null; } if(tickTimer){ clearInterval(tickTimer); tickTimer=null; } }
function pollSince(jobId){
  fetch('/status/'+encodeURIComponent(jobId)+'?since='+logCursor).then(r=>r.json()).then(d=>{
    applyStatus(d, jobId);
    if(!d || (d.status!=='done'&&d.status!=='error'&&d.status!=='cancelled')) pollTimer=setTimeout(()=>pollSince(jobId), 1000);
  }).catch(()=>{ pollTimer=setTimeout(()=>pollSince(jobId), 1500); });
}
function startUpdates(jobId){
  stopUpdates();
  if(window.EventSource){
    try{
      es=new EventSource('/stream/'+encodeURIComponent(jobId));
      es.onmessage=e=>{ try{ applyStatus(JSON.parse(e.data), jobId); }catch(err){} };
      es.onerror=()=>{ if(es){ es.close(); es=null; } pollSince(jobId); };
      return;
    }catch(e){}
  }
  pollSince(jobId);
}
const form=document.getElementById('auditForm');
if(form) form.addEventListener('submit', async e=>{
  e.preventDefault();
  if(!validate(form)) return;
  const fd=new FormData(form);
  const btn=document.getElementById('runBtn');
  btn.disabled=true;
  const outBtn=document.getElementById('outputsBtn'); if(outBtn) outBtn.style.display='none';
  const consoleEl=document.getElementById('console'), statusEl=document.getElementById('status'), barwrap=document.getElementById('barwrap');
  consoleEl.style.display='block'; consoleEl.innerHTML=''; barwrap.style.display='block';
  logCursor=0;
  setProgress(0,'Submitted  -  waiting for a free worker...');
  if(statusEl) statusEl.textContent='Submitted  -  waiting for a free worker...';
  announce('Audit submitted. Waiting for a worker.');
  startTs=Date.now();
  tickTimer=setInterval(()=>{ const t=document.getElementById('timer'); if(t) t.textContent=fmt(Math.floor((Date.now()-startTs)/1000)); },1000);
  const body=new URLSearchParams(); for(const [k,v] of fd.entries()) body.append(k,v);
  try{
    const resp=await fetch('/run',{method:'POST',body});
    const data=await resp.json();
    if(!resp.ok||data.error){
      if(statusEl) statusEl.innerHTML='<span class="err">'+esc(data.error||('HTTP '+resp.status))+'</span>';
      btn.disabled=false; return;
    }
    lastJob=data.job;
    pushStep(lastJob,'inputs');
    startUpdates(lastJob);
  }catch(err){
    if(statusEl) statusEl.innerHTML='<span class="err">Request failed: '+esc(err)+'</span>';
    btn.disabled=false;
  }
});

function finish(jobId){
  lastJob=jobId; stopUpdates();
  setProgress(100,'Complete  -  10/10 engines');
  const status=document.getElementById('status'); if(status) status.textContent='Audit complete  -  deep analysis ready.';
  const btn=document.getElementById('runBtn'); if(btn) btn.disabled=false;
  const outBtn=document.getElementById('outputsBtn');
  if(outBtn){ outBtn.style.display=''; outBtn.onclick=()=>goStep('outputs'); }
  toast('Audit complete  -  opening 10-engine analysis.','ok');
  announce('Audit complete.');
  const inputs=document.getElementById('page-inputs'); if(inputs) inputs.classList.remove('active');
  goStep('features', true);
}

// ---- fetched fragments with retry + recovery ----
async function fetchFragment(url, attempts){
  let lastErr;
  for(let i=0;i<attempts;i++){
    try{
      const r=await fetch(url);
      if(r.ok) return await r.text();
      if(r.status<500) return await r.text();
      lastErr=new Error('HTTP '+r.status);
    }catch(e){ lastErr=e; }
    if(i<attempts-1) await new Promise(ok=>setTimeout(ok,700*(i+1)));
  }
  throw lastErr||new Error('unreachable');
}
function failureCard(el, jobId, where, err){
  const id=corr();
  const offline=!navigator.onLine;
  el.innerHTML='<div class="err-state"><h3>'+(offline?'You appear to be offline':'Waking the service...')+'</h3>'+
    '<p>'+(offline?'Reconnect and retry  -  your audit data is still on the server.':
      'The service may be restarting (free-tier hosts sleep for ~60s). Retry in a moment.')+'</p>'+
    '<p>Correlation ID: <span class="corr">'+esc(id)+'</span> | '+esc(String(err||''))+'</p>'+
    '<div class="nav-btns"><button class="m3-btn" type="button" data-retry="1">Retry</button>'+
    '<button class="m3-btn outlined" type="button" data-jobs="1">Open Jobs</button></div></div>';
  el.querySelector('[data-retry]').onclick=()=>where(jobId,true);
  el.querySelector('[data-jobs]').onclick=()=>{ location.href='/jobs'; };
}
function loadFeatures(jobId, fromTab){
  lastJob=jobId;
  const el=document.getElementById('page-features'); if(!el) return;
  el.innerHTML='<div class="card"><div class="skel" style="height:22px"></div><div class="skel" style="height:14px;margin-top:10px"></div><div class="skel" style="height:14px;margin-top:10px"></div><p class="hint">Synthesizing 10-engine deep analysis  -  methodology, per-engine evidence, verification...</p></div>';
  setStep('step1','done'); setStep('step2','active'); setStep('step3','');
  if(!fromTab){ const i=document.getElementById('page-inputs'), o=document.getElementById('page-outputs'); if(i) i.classList.remove('active'); if(o) o.classList.remove('active'); }
  el.classList.add('active');
  fetchFragment('/page/analysis/'+encodeURIComponent(jobId),3).then(h=>{
    if(/Job not found/i.test(h)){ failureCard(el,jobId,loadFeatures,'Job not found'); return; }
    el.innerHTML=h+'<div class="nav-btns"><button class="m3-btn" type="button" onclick="goStep(\'outputs\')">Show Outputs  -  verified report -></button><button class="m3-btn outlined" type="button" onclick="goStep(\'inputs\')"><- Back to Inputs</button></div>';
    enhance(el); window.scrollTo({top:0,behavior:'smooth'});
  }).catch(err=>failureCard(el,jobId,loadFeatures,err));
}
function loadOutputs(jobId, fromTab){
  lastJob=jobId;
  const el=document.getElementById('page-outputs'); if(!el) return;
  el.innerHTML='<div class="card"><div class="skel" style="height:22px"></div><div class="skel" style="height:14px;margin-top:10px"></div><p class="hint">Compiling verified outputs  -  KPIs, proximity, citation gaps, off-page targets, downloads...</p></div>';
  setStep('step1','done'); setStep('step2','done'); setStep('step3','active');
  if(!fromTab){ const f=document.getElementById('page-features'); if(f) f.classList.remove('active'); }
  el.classList.add('active');
  fetchFragment('/page/outputs/'+encodeURIComponent(jobId),3).then(h=>{
    if(/Job not found/i.test(h)){ failureCard(el,jobId,loadOutputs,'Job not found'); return; }
    el.innerHTML=h+'<div class="nav-btns"><button class="m3-btn outlined" type="button" onclick="backToFeatures()"><- Back to Analysis</button><button class="m3-btn tonal" type="button" onclick="goStep(\'inputs\')">＋ New Audit</button></div>';
    enhance(el); window.scrollTo({top:0,behavior:'smooth'});
    toast('Outputs ready  -  verified competitive report below.','ok');
  }).catch(err=>failureCard(el,jobId,loadOutputs,err));
}
function backToFeatures(){
  setStep('step3',''); const o=document.getElementById('page-outputs'); if(o) o.classList.remove('active');
  setStep('step2','active'); const f=document.getElementById('page-features'); if(f) f.classList.add('active');
  pushStep(lastJob,'analysis'); window.scrollTo(0,0);
}

// ---- boot: deep links /jobs/<id>[#analysis|#outputs] ----
(async function bootFromUrl(){
  if(booted) return; booted=true;
  if(!boot) return;
  lastJob=boot;
  const hash=location.hash.replace('#','');
  let step=hash==='analysis'?'features':hash==='outputs'?'outputs':null;
  if(!step){
    try{
      const r=await fetch('/status/'+encodeURIComponent(boot)); const d=await r.json();
      step = d.status==='done' ? 'outputs' : 'inputs';
      if(d.status!=='done'&&d.status!=='error'){
        const bw=document.getElementById('barwrap'), c=document.getElementById('console');
        if(bw) bw.style.display='block'; if(c) c.style.display='block';
        setProgress(d.progress||0, d.stage||'Queued');
        startUpdates(boot);
      }
    }catch(e){ step='inputs'; }
  }
  goStep(step, false);
})();

// ---- confirm + undo for destructive actions ----
function confirmDialog(title, message, okLabel){
  return new Promise(resolve=>{
    const box=document.createElement('div'); box.className='confirm';
    box.innerHTML='<div class="confirm-box" role="alertdialog" aria-modal="true" aria-label="'+esc(title)+'">'+
      '<h3>'+esc(title)+'</h3><p>'+esc(message)+'</p><div class="confirm-actions">'+
      '<button type="button" class="m3-btn outlined" data-no>Cancel</button>'+
      '<button type="button" class="m3-btn" data-yes>'+esc(okLabel||'Delete')+'</button></div></div>';
    document.body.appendChild(box);
    const done=v=>{ box.remove(); resolve(v); };
    box.querySelector('[data-no]').onclick=()=>done(false);
    box.querySelector('[data-yes]').onclick=()=>done(true);
    box.querySelector('[data-yes]').focus();
    box.onclick=e=>{ if(e.target===box) done(false); };
  });
}
document.addEventListener('click', async e=>{
  const cp=e.target.closest('[data-copy-link]');
  if(cp){
    e.preventDefault();
    const url=location.origin+'/jobs/'+encodeURIComponent(lastJob||'');
    try{ await navigator.clipboard.writeText(url); toast('Read-only report link copied: '+url,'ok'); }
    catch(err){ toast('Copy failed  -  link: '+url,'bad'); }
    return;
  }
  const del=e.target.closest('[data-delete-id]');
  if(del){
    e.preventDefault();
    const id=del.getAttribute('data-delete-id');
    const ok=await confirmDialog('Delete this schedule?','The repeating audit will stop firing immediately. You can undo for 10 seconds after deleting.','Delete schedule');
    if(!ok) return;
    try{
      const r=await fetch('/schedules/delete',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'id='+encodeURIComponent(id)});
      if(!r.ok) throw new Error('HTTP '+r.status);
      toast('Schedule deleted.', 'ok', {label:'Undo', run:async()=>{
        await fetch('/schedules/undo',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'id='+encodeURIComponent(id)});
        location.reload();
      }});
      setTimeout(()=>location.reload(), 10500);
    }catch(err){ toast('Could not delete schedule: '+err,'bad'); }
  }
  const cancel=e.target.closest('[data-cancel-job]');
  if(cancel){
    e.preventDefault();
    const id=cancel.getAttribute('data-cancel-job');
    const ok=await confirmDialog('Cancel this queued job?','Queued jobs can be cancelled. A job already running cannot be stopped mid-audit.','Cancel job');
    if(!ok) return;
    const r=await fetch('/jobs/'+encodeURIComponent(id)+'/cancel',{method:'POST'});
    if(r.ok){ toast('Job cancelled.','ok'); setTimeout(()=>location.reload(),600); }
    else toast('Could not cancel job.','bad');
  }
  const retry=e.target.closest('[data-retry-job]');
  if(retry){
    e.preventDefault();
    const r=await fetch('/jobs/'+encodeURIComponent(retry.getAttribute('data-retry-job'))+'/retry',{method:'POST'});
    const d=await r.json();
    if(d.job){ toast('Retry queued: '+d.job,'ok'); location.href='/jobs/'+d.job; }
    else toast(d.error||'Retry failed.','bad');
  }
});

// ---- command palette (CmdK / Ctrl+K) ----
const palette=document.getElementById('palette');
const paletteInput=document.getElementById('paletteInput');
const paletteList=document.getElementById('paletteList');
let paletteItems=[], paletteIdx=0;
const COMMANDS=[
  {label:'Run a new audit', hint:'Audit', run:()=>{ location.href='/'; }},
  {label:'Go to Audit', hint:'Page', run:()=>{ location.href='/'; }},
  {label:'Go to Jobs board', hint:'Page', run:()=>{ location.href='/jobs'; }},
  {label:'Go to History & Trends', hint:'Page', run:()=>{ location.href='/history'; }},
  {label:'Go to Schedules', hint:'Page', run:()=>{ location.href='/schedules'; }},
  {label:'Go to Settings / Integrations', hint:'Page', run:()=>{ location.href='/settings'; }},
  {label:'See a sample audit (offline demo)', hint:'Sample', run:()=>{ location.href='/demo'; }},
  {label:'Toggle theme', hint:'Action', run:()=>{ if(themeBtn) themeBtn.click(); }},
  {label:'Toggle compact density', hint:'Action', run:()=>{ if(densityBtn) densityBtn.click(); }},
  {label:'Show deep analysis', hint:'Current job', run:()=>{ if(lastJob) goStep('features'); }},
  {label:'Show verified outputs', hint:'Current job', run:()=>{ if(lastJob) goStep('outputs'); }},
  {label:'Switch report view: Executive', hint:'View', run:()=>{ const s=document.getElementById('roleView'); if(s){s.value='exec'; s.dispatchEvent(new Event('change'));} }},
  {label:'Switch report view: Operator', hint:'View', run:()=>{ const s=document.getElementById('roleView'); if(s){s.value='operator'; s.dispatchEvent(new Event('change'));} }},
  {label:'Switch report view: Analyst', hint:'View', run:()=>{ const s=document.getElementById('roleView'); if(s){s.value='analyst'; s.dispatchEvent(new Event('change'));} }},
  {label:'Save current report view', hint:'Action', run:()=>{ const b=document.getElementById('saveViewBtn'); if(b) b.click(); else toast('Open a report to save a view.','ok'); }},
  {label:'Open saved report view', hint:'Action', run:()=>{ try{ const v=JSON.parse(localStorage.getItem('sovra-saved-view')||'null'); if(v&&v.job){ location.href='/jobs/'+encodeURIComponent(v.job)+(v.role?('#outputs'):''); localStorage.setItem('sovra-report-role', v.role||'exec'); } else toast('No saved view yet.','ok'); }catch(e){ toast('No saved view yet.','ok'); } }},
  {label:'Copy executive summary', hint:'Action', run:()=>{ const b=document.getElementById('copyExecSummary'); if(b) b.click(); }},
  {label:'Copy shareable report link', hint:'Action', run:()=>{ const b=document.querySelector('[data-copy-link]'); if(b) b.click(); else if(lastJob && navigator.clipboard){ navigator.clipboard.writeText(location.origin+'/jobs/'+lastJob); toast('Shareable link copied.','ok'); } }},
  {label:'Export Action Center CSV', hint:'Export', run:()=>{ const b=document.getElementById('exportActionsCsv'); if(b) b.click(); }},
  {label:'Export Jira CSV', hint:'Export', run:()=>{ const b=document.getElementById('exportActionsJira'); if(b) b.click(); }},
  {label:'Open Executive PDF', hint:'Export', run:()=>{ if(lastJob) window.open('/files/'+encodeURIComponent(lastJob)+'/report.pdf','_blank'); }},
  {label:'Download report bundle (ZIP)', hint:'Export', run:()=>{ if(lastJob) location.href='/files/'+encodeURIComponent(lastJob)+'/bundle.zip'; }},
];
function renderPalette(){
  if(!paletteList) return;
  const q=(paletteInput?paletteInput.value:'').toLowerCase().trim();
  const items=COMMANDS.filter(c=>c.label.toLowerCase().includes(q));
  (window.__PALETTE_JOBS__||[]).forEach(j=>{
    if((j.job+' '+j.brand+' '+j.status).toLowerCase().includes(q))
      items.push({label:'Job '+j.job.slice(-8)+' | '+(j.brand||'audit')+' | '+j.status, hint:'Job',
        run:()=>{ location.href='/jobs/'+j.job; }});
  });
  paletteItems=items; paletteIdx=0;
  paletteList.innerHTML='';
  items.forEach((c,i)=>{
    const li=document.createElement('li'); li.setAttribute('role','option'); li.id='palette-opt-'+i;
    li.setAttribute('aria-selected', i===0?'true':'false');
    const t=document.createElement('span'); t.textContent=c.label;
    const k=document.createElement('span'); k.className='pk'; k.textContent=c.hint;
    li.append(t,k);
    li.onclick=()=>closePalette(c);
    paletteList.appendChild(li);
  });
  if(!items.length){ const li=document.createElement('li'); li.textContent='No matches'; paletteList.appendChild(li); }
  if(paletteInput) paletteInput.setAttribute('aria-activedescendant','palette-opt-0');
}
function closePalette(run){
  if(!palette) return;
  palette.hidden=true;
  if(run) setTimeout(()=>run(),10);
}
async function openPalette(){
  if(!palette) return;
  palette.hidden=false;
  if(paletteInput){ paletteInput.value=''; paletteInput.focus(); }
  try{
    const r=await fetch('/api/jobs'); const d=await r.json();
    window.__PALETTE_JOBS__=d.jobs||[];
  }catch(e){ window.__PALETTE_JOBS__=[]; }
  renderPalette();
}
if(paletteBtn) paletteBtn.onclick=openPalette;
if(palette) palette.addEventListener('click',e=>{ if(e.target.dataset.close) closePalette(); });
document.addEventListener('keydown', e=>{
  if((e.metaKey||e.ctrlKey) && e.key.toLowerCase()==='k'){ e.preventDefault(); if(palette&&!palette.hidden) closePalette(); else openPalette(); return; }
  if(!palette||palette.hidden) return;
  if(e.key==='Escape'){ e.preventDefault(); closePalette(); }
  else if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault();
    if(!paletteItems.length) return;
    paletteIdx=(paletteIdx+(e.key==='ArrowDown'?1:-1)+paletteItems.length)%paletteItems.length;
    paletteList.querySelectorAll('li').forEach((li,i)=>li.setAttribute('aria-selected', i===paletteIdx?'true':'false'));
    if(paletteInput) paletteInput.setAttribute('aria-activedescendant','palette-opt-'+paletteIdx);
    paletteList.children[paletteIdx].scrollIntoView({block:'nearest'});
  } else if(e.key==='Enter'){
    e.preventDefault();
    const item=paletteItems[paletteIdx]; if(item) closePalette(item.run);
  }
});
if(paletteInput) paletteInput.addEventListener('input', renderPalette);
window.goStep=goStep;
window.loadFeatures=loadFeatures;
window.loadOutputs=loadOutputs;
window.backToFeatures=backToFeatures;
