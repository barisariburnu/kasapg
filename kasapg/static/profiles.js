'use strict';
const kinds = {
  target: ['Hedefler', 'Hedef veritabanı', 'PostgreSQL bağlantısını bir kez kaydedin. Geri yüklerken profili seçin.'],
  storage: ['Depolama alanları', 'Depolama alanı', 'Yerel veya SFTP üzerinden okunacak yedek dizinlerini tanımlayın.'],
  source: ['Kaynaklar', 'Kaynak veritabanı', 'Yedek grubunu bir depolama alanına ve isteğe bağlı varsayılan hedefe bağlayın.']
};
let currentKind='target', editing=null;
const schemaOptions=new Map();
const byId=id=>state.profiles.find(p=>p.id===id);
const ofKind=kind=>state.profiles.filter(p=>p.kind===kind);
const choices=kind=>ofKind(kind).map(p=>[p.id,p.name+(p.enabled?'':' (pasif)')]);

function fillTargets(preferred) {
  const select=$('profile');
  select.replaceChildren(new Option('Hedef seçin',''),...state.targets.map(p=>
    new Option(p.name+(p.database?' · '+p.database:''),p.id)));
  if(preferred && state.targets.some(t=>t.id===preferred)) select.value=preferred;
  else if(!preferred && state.targets.length===1) select.value=state.targets[0].id;
  select.onchange=()=>{
    const target=state.targets.find(p=>p.id===select.value);
    $('schema').value=target?.schema||selected.s.name;
    $('schemas').replaceChildren(...(schemaOptions.get(select.value)||[]).map(n=>new Option(n,n)));
    $('prepare').disabled=!target;
    $('warning').textContent=!state.targets.length?'Devam etmek için bir hedef ekleyin.':
      !target?'Etkin bir hedef seçin.':'';
  };
  select.onchange();
}
$('quickAdd').onclick=()=>editProfile('target');
$('profiles').onclick=()=>guard(async()=>{
  state=await api('/api');
  page(false,true);
  showProfiles();
});
function showProfiles(kind=currentKind) {
  currentKind=kind;
  const [,title,description]=kinds[kind];
  $('kinds').replaceChildren(...Object.entries(kinds).map(([key,[name]])=>
    btn(name,()=>showProfiles(key),key===kind?'current':'')));
  $('description').textContent=description;
  $('addProfile').textContent='+ '+title+' ekle';
  $('addProfile').onclick=()=>editProfile(kind);
  const records=$('records');
  records.replaceChildren();
  if(!ofKind(kind).length) records.append(el('p','Henüz kayıt yok.','message'));
  for(const row of ofKind(kind)) {
    const wrap=el('div',undefined,'record'), text=el('div'), actions=el('div',undefined,'actions');
    let detail;
    if(kind==='target') detail=row.host+' · '+row.database+(row.schema?' / '+row.schema:'')+' · TLS '+row.sslmode;
    if(kind==='source') detail=byId(row.storage)?.name+' / '+row.label+' → '+(byId(row.target)?.name||'Her seferinde seç');
    if(kind==='storage') detail=row.mode==='local'?'Yerel · '+(row.directory||'Kök dizin'):'SFTP · '+row.host;
    text.append(el('b',row.name+(row.enabled?'':' · Pasif')),el('small',detail));
    actions.append(btn('Düzenle',()=>editProfile(kind,row)),btn('Sil',async()=>{
      if(!confirm('“'+row.name+'” profili silinsin mi? Yedekler ve veritabanı korunur.')) return;
      await changed(await api('/api/profiles/'+row.id+'/delete',{}));
    },'remove'));
    wrap.append(icon(kind==='storage'?'server':'db'),text,actions);
    records.append(wrap);
  }
}

function editProfile(kind,row={}) {
  editing={kind,id:row.id};
  $('editTitle').textContent=kinds[kind][1]+(row.id?' düzenle':' ekle');
  $('editMessage').textContent='';
  $('probe').hidden=kind==='source';
  const fields=$('fields');
  fields.replaceChildren();
  function field(key,label,options={}) {
    const block=el('label',label), input=el(options.choices?'select':'input');
    input.name=key;
    if(options.choices) input.append(...options.choices.map(([id,name])=>new Option(name,id)));
    else {
      input.type=options.type||'text';
      input.maxLength=options.length||128;
      input.placeholder=options.hint||'';
    }
    if(options.type==='checkbox') {
      input.checked=row[key]??true; block.className='check'; block.prepend(input);
    } else {
      input.required=!options.optional;
      input.value=row[key]??options.value??'';
      block.append(input);
    }
    fields.append(block);
    return input;
  }
  function keyFile(name,label,group,empty,required=false) {
    const choices=[['',empty],...state.files[group].map(file=>[file,file])];
    return field(name,label,{choices,optional:!required});
  }
  field('name','Profil adı',{length:80});
  if(kind==='source') {
    const storage=field('storage','Depolama alanı',{choices:[['','Depolama seçin'],...choices('storage')]});
    const label=field('label','Yedek grubu',{hint:'Dosya adındaki veritabanı etiketi'});
    label.setAttribute('list','labels');
    const labels=el('datalist'); labels.id='labels'; fields.append(labels);
    function discover(){
      const names=new Set(state.items.filter(i=>i.storage===storage.value).map(i=>i.label));
      labels.replaceChildren(...Array.from(names,n=>new Option(n,n)));
    }
    storage.onchange=()=>{label.value='';discover();}; discover();
    field('target','Varsayılan hedef',{choices:[['','Her seferinde seç'],...choices('target')],optional:true});
    if(!ofKind('storage').length) $('editMessage').textContent='Önce Depolama alanları sekmesinden bir dizin ekleyin.';
  } else {
    const mode=kind==='storage'?field('mode','Erişim türü',{choices:[['local','Yerel'],['sftp','SFTP']],value:'local'}):null;
    const host=field('host','Sunucu');
    const port=field('port','Port',{type:'number',value:mode?22:5432});
    port.min='1'; port.max='65535';
    const user=field('user','Kullanıcı adı');
    if(mode) {
      const dir=field('directory','Yedek dizini',{length:512});
      const ssh=keyFile('ssh_key','SSH özel anahtarı','ssh','SSH anahtarı seçin',true);
      const hint=el('p','SFTP için özel dizindeki ssh klasörüne anahtar, known_hosts dosyasına doğrulanmış sunucu kaydı ekleyin.');
      fields.append(hint);
      keyFile('decryption_key','Databasus anahtarı','databasus','Anahtarsız katalog');
      const interval=field('scan_seconds','Tarama aralığı (sn)',{type:'number',value:300});
      const stable=field('stable_seconds','Dosya bekleme süresi (sn)',{type:'number',value:60});
      interval.min=30; stable.min=0; interval.max=stable.max=86400;
      field('recursive','Alt dizinleri tara',{type:'checkbox'});
      function update() {
        const local=mode.value==='local';
        for(const input of [host,port,user,ssh]) input.parentNode.hidden=input.disabled=local;
        hint.hidden=local||state.files.ssh.length>0;
        dir.required=!local;
        dir.placeholder=local?'İzinli kök için boş bırakın':'Mutlak uzak dizin';
      }
      mode.onchange=()=>{dir.value='';update();}; update();
    } else {
      field('database','Veritabanı',{length:63});
      const pass=field('password','Parola',{type:'password',optional:!!row.id,length:4096,
        hint:row.id?'Değiştirmeyecekseniz boş bırakın':''});
      pass.autocomplete='new-password';
      const tls=field('sslmode','TLS güvenliği',{choices:[['verify-full','Sertifika ve sunucu adı doğrulaması'],
        ['require','Şifreli bağlantı'],['disable','Kapalı · yalnızca izole test ağı']],value:'verify-full'});
      const ca=keyFile('ca','Sertifika otoritesi','ca','Sistem sertifikaları');
      tls.onchange=()=>{ca.parentNode.hidden=ca.disabled=tls.value!=='verify-full'||!state.files.ca.length;};
      tls.onchange();
      const schema=field('schema','Varsayılan hedef şema (isteğe bağlı)',{optional:true,length:63,hint:'Kaynak şema adını kullan'});
      const schemas=el('datalist'); schemas.id='editableSchemas'; fields.append(schemas);
      schema.setAttribute('list','editableSchemas');
    }
  }
  field('enabled','Etkin',{type:'checkbox'});
  $('editor').showModal();
}
function payload() {
  const fields=new FormData($('editForm'));
  const params={...editing,...Object.fromEntries(fields),enabled:fields.has('enabled')};
  if(fields.has('port')) params.port=Number(params.port);
  if(params.kind==='storage') {
    params.recursive=fields.has('recursive');
    params.scan_seconds=Number(params.scan_seconds);
    params.stable_seconds=Number(params.stable_seconds);
  }
  return params;
}
async function changed(response) {
  if(response.job) await wait(response.job,'Dizinler taranıyor…');
  state=await api('/api');
  if(dialog.open) fillTargets(response.id);
  else {showProfiles(); notify(state.error||'Profiller güncellendi.',!!state.error);}
}
async function handleEdit(test) {
  if(!$('editForm').reportValidity()) return;
  const data=payload();
  $('editMessage').textContent=test?'Bağlantı sınanıyor…':'Kaydediliyor…';
  $('saveProfile').disabled=$('probe').disabled=$('cancelEdit').disabled=true;
  try {
    const result=await api(test?'/api/profiles/test':'/api/profiles',data);
    if(test) {
      if(result.schemas) {
        $('editableSchemas').replaceChildren(...result.schemas.map(n=>new Option(n,n)));
        $('editMessage').textContent='Bağlantı başarılı. Yazılabilir şema sayısı '+result.schemas.length+'.';
      } else $('editMessage').textContent='Bağlantı başarılı. '+result.count+' dosya bulundu.';
    } else {
      if(data.kind==='target') schemaOptions.set(result.id,Array.from($('editableSchemas').options,o=>o.value));
      $('editor').close();
      await changed(result);
    }
  } finally {
    $('saveProfile').disabled=$('probe').disabled=$('cancelEdit').disabled=false;
  }
}
$('editForm').oninput=()=>{$('editMessage').textContent='';};
$('editForm').onsubmit=e=>{e.preventDefault();guard(()=>handleEdit(false));};
$('probe').onclick=()=>guard(()=>handleEdit(true));
$('editor').onclose=()=>{$('fields').replaceChildren();editing=null;};
$('editor').oncancel=e=>{if($('saveProfile').disabled)e.preventDefault();};
$('cancelEdit').onclick=()=>$('editor').close();
