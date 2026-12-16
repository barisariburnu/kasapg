'use strict';
const $ = id => document.getElementById(id);
const icons = {
  db:'<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5M3 12a9 3 0 0 0 18 0"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  exit:'<path d="M10 3H4v18h6m5-15 6 6-6 6M9 12h12"/>',
  search:'<circle cx="10" cy="10" r="7.5"/><path d="m16 16 5 5"/>',
  refresh:'<path d="M3 11a9 9 0 0 1 15-6l3 3m0-6v6h-6M21 13a9 9 0 0 1-15 6l-3-3m0 6v-6h6"/>',
  server:'<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h1m-1 12h1"/>',
  folder:'<path d="M2 5h7l3 3h10v12H2Z"/>',
  table:'<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M2 15h20M9 9v12"/>',
  right:'<path d="m9 6 6 6-6 6"/>',down:'<path d="m6 9 6 6 6-6"/>',
  restore:'<path d="M3 11a9 9 0 1 1 2 7M3 4v7h7m2-4v6l4 2"/>'
};
function icon(key) {
  const template=document.createElement('template');
  template.innerHTML='<svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+icons[key]+'</svg>';
  return template.content.firstChild;
}
document.querySelectorAll('[data-icon]').forEach(el=>el.replaceWith(icon(el.dataset.icon)));
function el(tag, text, cls) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function btn(label, handler, cls, symbol) {
  const node=el('button',label,cls);
  if(symbol) node.prepend(icon(symbol));
  node.type='button'; node.onclick=()=>guard(handler); return node;
}
const dialog=document.querySelector('dialog');
const date=t=>t?new Date(t*1000).toLocaleString('tr-TR',{dateStyle:'medium',timeStyle:'short'}):'—';
const bytes=b=>b>=1e9?(b/1e9).toLocaleString('tr-TR',{maximumFractionDigits:2})+' GB':(b/1e6).toLocaleString('tr-TR',{maximumFractionDigits:2})+' MB';
const matches=(value,query)=>value.toLocaleLowerCase('tr').includes(query.trim().toLocaleLowerCase('tr'));
let state,item,cat,selected,busy=false,revision=0;
function notify(text='',error=false) {
  $('notice').hidden=!text; $('notice').textContent=text; $('notice').className=error?'error':'';
}
function signedIn(yes) {
  $('login').hidden=yes; $('screen').hidden=!yes; $('leave').hidden=!yes;
  document.querySelector('nav').hidden=!yes;
  if(!yes) {dialog.close(); $('editor').close(); $('login').reset();}
}
async function api(path, body) {
  const res=await fetch('.'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-KasaPG':'1'},body:JSON.stringify(body)});
  if(res.status===401) signedIn(false);
  const data=await res.json();
  if(!res.ok) throw Error(typeof data.detail==='string'?data.detail:'İstek doğrulanamadı.');
  return data;
}
async function guard(fn) {
  try {await fn();} catch(e) {
    if($('editor').open) $('editMessage').textContent=e.message;
    else if(dialog.open) $('warning').textContent=e.message;
    else if(!$('login').hidden) $('login').querySelector('[role=alert]').textContent=e.message;
    else notify(e.message,true);
  }
}
async function wait(key, message) {
  busy=true; $('rescan').disabled=true; notify(message);
  try {
    while(true) {
      const job=await api('/api/jobs/'+key);
      if(job.status==='error') throw Error(job.error);
      if(job.status==='ok') return job.result;
      await new Promise(resolve=>setTimeout(resolve,750));
    }
  } finally {busy=false; $('rescan').disabled=false; notify();}
}
function filtered() {
  return state.items.filter(i=>(!$('group').value||i.group===$('group').value) &&
    matches(i.source_name+' '+i.file+' '+i.storage_name,$('filter').value));
}
function list() {
  const found=filtered();
  $('list').replaceChildren();
  if(!found.length) $('list').append(el('p',state.items.length?'Eşleşen yedek yok.':'Yedek bulunamadı.','message'));
  for(const i of found) {
    const row=btn('',()=>openBackup(i),'backup'+(i.id===item?.id?' selected':''));
    const label=el('span'); label.append(el('b',i.source_name),el('small',date(i.modified)+' · '+i.storage_name));
    row.append(icon('db'),label,el('em',bytes(i.size)));
    if(i.encrypted) row.append(icon('lock'));
    row.append(icon('right')); row.title=i.file;
    $('list').append(row);
  }
}
function details(pairs) {
  const dl=el('dl');
  for(const [key,value] of pairs) {
    const div=el('div'); div.append(el('dt',key),el('dd',value??'—')); dl.append(div);
  }
  return dl;
}
let catalogLoading=false, catalogError='';
async function openBackup(i) {
  if(busy||catalogLoading) return;
  item=i; cat=null; selected=null; catalogError=''; const rev=++revision;
  list(); render();
  if(!i || i.reason) return;
  const result=await api('/api/catalog/'+i.id);
  if(rev!==revision) return;
  cat=result;
  if(!cat && i.mode==='local') await readCatalog();
  else render();
}
async function readCatalog() {
  if(busy||catalogLoading) return;
  const key=item.id, rev=revision;
  catalogLoading=true;catalogError='';render();
  try {
    await wait((await api('/api/catalog/'+key,{})).job,'Arşiv okunuyor. Büyük dosyalarda bu işlem zaman alabilir.');
    const result=await api('/api/catalog/'+key);
    if(!result) throw Error('Katalog yenilendi. İçeriği tekrar açın.');
    if(rev===revision) cat=result;
  } catch(e) {
    if(rev===revision) catalogError=e.message;
  } finally {
    catalogLoading=false;
    if(rev===revision) render();
  }
}
function render(files=false) {
  const pane=$('detail'); pane.replaceChildren();
  if(!item) {
    const empty=el('div','Görüntülenecek bir yedek yok.','message');
    if(!ofKind('storage').length) {
      empty.textContent='Yedekleri listelemek için yerel bir dizin veya SFTP sunucusu ekleyin.';
      empty.append(btn('Yedek kaynağı ekle',()=>{page(false,true);showProfiles('storage');editProfile('storage');},'primary','folder'));
    }
    pane.append(empty);return;
  }
  const heading=el('h2',cat?.database||item.label); heading.prepend(icon('db')); pane.append(heading);
  pane.append(details([[cat?'Arşiv tarihi':'Değiştirilme',cat?.created||date(item.modified)],['Boyut',bytes(item.size)],
    ['Biçim',cat?'Custom · '+cat.compression:item.encrypted?'Databasus':item.reason?'—':'Custom'],
    ['PostgreSQL',cat?.version?.split(' ')[0]],['Şifreleme',item.encrypted?'AES-256-GCM':'Yok'],
    ['İçerik',cat?cat.schemas.length+' şema · '+cat.count+' tablo':'—']]));
  const tabs=el('div',undefined,'tabs');
  tabs.append(btn('İçerik',()=>render(),files?'':'current'),btn('Dosya bilgileri',()=>render(true),files?'current':''));
  pane.append(tabs);
  if(files) {
    const block=el('div',undefined,'files');
    block.append(details([['Dosya',item.file],['Yedek kimliği',item.backup_id],['Metadata',item.paired?'Eşleşti':'Yok'],
      ['Değiştirilme',date(item.modified)],['Dosya adı zamanı',item.stamp?.replace('T',' ')],['pg_dump',cat?.dump_version],
      ['Eklentiler',cat?.extensions.join(', ')],['Veri girdisi',cat?.data_count],['Tanımsız veri girdisi',cat?.unmatched],['Belirsiz girdi',cat?.ambiguous]]));
    pane.append(block); return;
  }
  if(!cat) {
    const loading=item.encrypted?'Şifre çözülüyor, şema ve tablolar okunuyor…':'Şema ve tablolar okunuyor…';
    const note=el('div',item.reason||catalogError||(catalogLoading?loading:'Seçilen yedek geçici çalışma alanında okunacak.'),'catalogNote');
    note.setAttribute('role',catalogError||item.reason?'alert':'status');
    if(!item.reason&&!catalogLoading) note.append(btn(catalogError?'Tekrar dene':'İçeriği aç',readCatalog,'primary','folder'));
    pane.append(note); return;
  }
  const search=el('label',undefined,'search'), input=el('input'), tree=el('div',undefined,'tree');
  input.type='search'; input.placeholder='Şema veya tablo ara…'; input.setAttribute('aria-label','Şema veya tablo ara');
  search.append(icon('search'),input);
  const restore=btn('Geri yüklemeyi planla',showPlan,'primary','restore');
  restore.id='restore'; restore.disabled=!selected;
  pane.append(search,tree,restore);
  const expanded=new Set([selected?.s.id||cat.schemas.find(s=>s.tables.length)?.id]);
  function draw() {
    tree.replaceChildren();
    function choose(s,t) {selected={s,t}; restore.disabled=false; draw();}
    for(const s of cat.schemas) {
      const tables=s.tables.filter(t=>matches(s.name,input.value)||matches(t.name,input.value));
      if(!tables.length&&!matches(s.name,input.value)) continue;
      const open=!!input.value||expanded.has(s.id);
      const row=el('div',undefined,'row'+(selected?.s===s&&!selected.t?' selected':''));
      const toggle=btn('',()=>{if(input.value) input.value=''; if(open) expanded.delete(s.id); else expanded.add(s.id); draw();},'toggle',open?'down':'right');
      toggle.setAttribute('aria-label',s.name+' şemasını aç veya kapat'); toggle.setAttribute('aria-expanded',String(open));
      const select=btn('',()=>choose(s),'','folder');
      select.append(el('b',s.name),el('small',s.tables.length+' tablo'));
      row.append(toggle,select); tree.append(row);
      if(open) for(const t of tables) {
        const child=el('div',undefined,'row child'+(selected?.t===t?' selected':''));
        const pick=btn(t.name,()=>choose(s,t),'','table');
        pick.append(el('small',t.data_id?'Yapı ve veri':'Yalnızca yapı')); child.append(pick); tree.append(child);
      }
    }
    if(!tree.children.length) tree.append(el('p','Eşleşen nesne bulunamadı.','message'));
  }
  input.oninput=draw; draw();
}
async function refresh(follow=true) {
  state=await api('/api'); signedIn(true);
  const current=$('group').value;
  const groups=state.profiles.filter(p=>p.kind==='source' && p.enabled);
  $('group').replaceChildren(new Option('Tüm veritabanları',''),...groups.map(p=>new Option(p.name,p.id)));
  if(groups.some(p=>p.id===current)) $('group').value=current;
  $('group').hidden=!groups.length;
  $('source').replaceChildren(icon('server'),document.createTextNode(state.items.length+' yedek · '+state.targets.length+' kayıtlı hedef'));
  notify(state.error,true);
  if(state.active&&follow) {
    await wait(state.active,'Devam eden işlem bekleniyor…'); return refresh(false);
  }
  const rows=filtered();
  await openBackup(rows.find(i=>i.id===item?.id)||rows[0]);
  if(state.error) notify(state.error,true);
}
function showPlan() {
  const {s,t}=selected;
  $('selection').textContent='Kaynak · '+item.source_name+' / '+s.name+(t?'.'+t.name:' (tüm şema)');
  $('schema').value=s.name; $('tableLabel').hidden=!t; $('table').required=!!t; $('table').value=t?.name||'';
  $('structure').checked=!!t&&!t.data_id;
  $('plan').hidden=false; $('approval').hidden=true;
  fillTargets(item.preferred);
  dialog.showModal();
}
$('plan').onsubmit=e=>{
  e.preventDefault();
  guard(async()=>{
    $('prepare').disabled=true; $('quickAdd').disabled=true; $('warning').textContent='Prova sürüyor…';
    const data={backup:item.id,schema_id:selected.s.id,table_id:selected.t?.id||'',profile:$('profile').value,
                schema:$('schema').value,table:$('table').value,structure:$('structure').checked};
    try {
      const result=await wait((await api('/api/plans',data)).job,'Prova sürüyor…');
      if(!dialog.open) return;
      $('plan').hidden=true; $('warning').textContent='';
      const panel=$('approval'); panel.hidden=false;
      panel.replaceChildren(el('p','Prova başarılı · '+(data.structure?'Yalnızca yapı':'Yapı ve veri')),
        el('p',result.host+' / '+result.database+' / '+result.schema+'.'+(result.table||'*')),
        el('p',Object.keys(result.rows).length+' tablo · '+Object.values(result.rows).reduce((a,b)=>a+b,0)+' satır'),
        el('p','Onay süresi '+date(result.expires)+' tarihinde sona erer.'),
        btn('Onayla ve hedefe yükle',async()=>{
          const job=await api('/api/plans/'+result.token+'/approve',{});
          dialog.close(); await wait(job.job,'Hedefe aktarılıyor…'); notify('Geri yükleme tamamlandı.');
        },'primary'));
    } finally {$('prepare').disabled=false; $('quickAdd').disabled=false;}
  });
};
let setup=false;
async function session() {
  const status=await api('/session');
  if(status.active) return refresh();
  setup=status.setup;
  const form=$('login');
  if(setup && !['localhost','127.0.0.1','[::1]'].includes(location.hostname)) {
    signedIn(false);
    form.replaceChildren(el('h1','İlk kurulum gerekli'),
      el('p','Önce yerel panelden veya SSH tüneli üzerinden uygulama parolasını oluşturun. Ardından bu sayfayı yenileyin.'),
      btn('Yenile',()=>location.reload(),'primary'));
    return;
  }
  form.querySelector('h1').textContent=setup?'İlk kurulum':'Oturum aç';
  form.querySelector('button').textContent=setup?'Parola oluştur ve başla':'Giriş yap';
  $('setupHint').hidden=$('repeatLabel').hidden=!setup;
  form.repeat.required=setup;
  form.password.autocomplete=setup?'new-password':'current-password';
  signedIn(false);
}
$('login').onsubmit=e=>{
  e.preventDefault();
  guard(async()=>{
    const form=e.target, password=form.password.value;
    if(setup&&password!==form.repeat.value) throw Error('Parolalar eşleşmiyor.');
    const button=form.querySelector('button');
    button.disabled=true;
    try {
      await api(setup?'/setup':'/login',{password});
      form.reset(); form.querySelector('[role=alert]').textContent='';
      if(setup) {location.reload();return;}
      await refresh();
    } finally {button.disabled=false;}
  });
};
$('filter').oninput=list;
$('group').onchange=()=>guard(()=>openBackup(filtered()[0]));
$('close').onclick=()=>dialog.close();
$('rescan').onclick=()=>guard(async()=>{await wait((await api('/api/scan',{})).job,'Dizin taranıyor…');await refresh();});
$('leave').onclick=()=>guard(async()=>{await api('/logout',{});location.reload();});
function page(history,manager=false) {
  $('manager').hidden=!manager;
  $('profiles').classList.toggle('current',manager);
  notify();
  $('home').classList.toggle('current',!history); $('events').classList.toggle('current',history);
  $('workspace').hidden=history; $('history').hidden=!history; $('source').hidden=history; $('rescan').hidden=history;
  $('screen').querySelector('h1').textContent=history?'İşlem geçmişi':'Yedekler';
  if(manager) {
    $('home').classList.remove('current');
    $('workspace').hidden=$('source').hidden=$('rescan').hidden=true;
    $('screen').querySelector('h1').textContent='Profiller';
  }
}
$('home').onclick=()=>{page(false);guard(()=>refresh());};
$('events').onclick=()=>guard(async()=>{
  page(true); const logs=await api('/api/history'); $('history').replaceChildren();
  if(!logs.length) $('history').append(el('p','Henüz işlem yok.','message'));
  for(const r of logs) {
    const row=el('div'); row.append(el('b',r.label),el('span',date(r.start)),el('span',r.status==='ok'?'Tamamlandı':'Başarısız'));
    $('history').append(row);
  }
});
document.addEventListener('DOMContentLoaded',()=>guard(session));
