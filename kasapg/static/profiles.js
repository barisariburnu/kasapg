'use strict';
const kinds = {
  storage: ['Yedek kaynakları', 'Yedek kaynağı', 'Yedeklerin bulunduğu klasörü bir kez ekleyin. Bu klasördeki tüm veritabanları otomatik listelenir.'],
  target: ['Hedefler', 'Hedef veritabanı', 'Geri yükleme yapacağınız PostgreSQL veritabanlarını kaydedin.']
};
let currentKind='storage', editing=null;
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
  if(!ofKind(kind).length) records.append(el('p',kind==='storage'?
    'Henüz kaynak yok. Bu sunucudaki yedekler için Yerel, başka bir sunucu için SFTP seçin.':
    'Bir hedef eklediğinizde geri yükleme sırasında bağlantı bilgilerini tekrar girmeniz gerekmez.','message'));
  function record(row,detail,symbol) {
    const wrap=el('div',undefined,'record '+row.kind), text=el('div'), actions=el('div',undefined,'actions');
    text.append(el('b',row.name+(row.enabled?'':' · Pasif')),el('small',detail));
    if(row.kind==='storage') actions.append(btn('Veritabanı eşle',()=>editProfile('source',{storage:row.id}),'link'));
    actions.append(btn('Düzenle',()=>editProfile(row.kind,row)),btn('Sil',async()=>{
      if(!confirm('“'+row.name+'” kaydı silinsin mi? Yedekler ve veritabanı korunur.')) return;
      await changed(await api('/api/profiles/'+row.id+'/delete',{}));
    },'remove'));
    wrap.append(icon(symbol),text,actions);
    records.append(wrap);
  }
  for(const row of ofKind(kind)) {
    if(kind==='target') {
      record(row,row.host+' · '+row.database+(row.schema?' / '+row.schema:'')+' · TLS '+row.sslmode,'db');
      continue;
    }
    const files=state.items.filter(i=>i.storage===row.id);
    const location=row.mode==='local'?'Yerel · '+(row.directory||'Yedek klasörü'):'SFTP · '+row.host+' · '+row.directory;
    record(row,location+' · '+files.length+' yedek','server');
    const mappings=ofKind('source').filter(m=>m.storage===row.id);
    for(const m of mappings) record(m,m.label+' → '+(byId(m.target)?.name||'Hedef aktarım sırasında seçilir'),'db');
    if(!mappings.length) records.append(el('p','İsteğe bağlı olarak bir veritabanına görünen ad ve varsayılan hedef atayabilirsiniz.','mappingNote'));
  }
}

function editProfile(kind,row={}) {
  editing={kind,id:row.id};
  $('editTitle').textContent=kind==='source'?(row.id?'Eşlemeyi düzenle':'Veritabanı eşle'):kinds[kind][1]+(row.id?' düzenle':' ekle');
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
  fields.dataset.kind=kind;
  const name=field('name',kind==='storage'?'Kaynak adı':kind==='target'?'Hedef adı':'Görünen ad',{length:80});
  if(kind==='source') {
    fields.prepend(el('p','Kaynak · '+byId(row.storage).name,'context'));
    const storage=el('input'); storage.type='hidden'; storage.name='storage'; storage.value=row.storage; fields.append(storage);
    const names=new Set(state.items.filter(i=>i.storage===row.storage).map(i=>i.label));
    if(row.label) names.add(row.label);
    const label=field('label','Veritabanı / yedek grubu',{choices:[['','Veritabanı seçin'],...Array.from(names,n=>[n,n])]});
    name.parentNode.before(label.parentNode);
    label.onchange=()=>{if(!row.id) name.value=label.value.slice(0,80);};
    field('target','Varsayılan hedef',{choices:[['','Aktarım sırasında seç'],...choices('target')],optional:true});
    if(!names.size) $('editMessage').textContent='Bu kaynakta henüz yedek bulunamadı. Kaynağın bağlantısını kontrol edip yeniden tarayın.';
  } else {
    const mode=kind==='storage'?field('mode','Erişim türü',{choices:[['local','Yerel'],['sftp','SFTP']],value:'local'}):null;
    const host=field('host','Sunucu');
    const port=field('port','Port',{type:'number',value:mode?22:5432});
    port.min='1'; port.max='65535';
    const user=field('user','Kullanıcı adı');
    if(mode) {
      const explanation=el('p',undefined,'context');
      mode.parentNode.after(explanation);
      const dir=field('directory','Yedek dizini',{length:512});
      const ssh=keyFile('ssh_key','SSH anahtarı','ssh','Bilgisayarımdan yükle');
      const upload=el('input'); upload.type='file'; upload.id='uploadSSH';
      const picker=el('label','SSH özel anahtar dosyası','fileField');
      picker.append(upload,el('small',row.has_upload?'Anahtar kayıtlı. Değiştirmek için yeni dosya seçin.':
        'Parolasız OpenSSH veya PEM · En fazla 32 KB. Kaydettiğinizde anahtar şifrelenir.'));
      const pin=field('fingerprint','SSH sunucu parmak izi',{hint:'SHA256:…'});
      pin.parentNode.before(picker);
      pin.parentNode.append(el('small','Sunucu yöneticisinden doğruladığınız SHA256 değerini girin.'));
      const extra=el('details'); extra.append(el('summary','Tarama ve şifreleme ayarları'));
      const grid=el('div',undefined,'extraGrid'); extra.append(grid);
      const decrypt=keyFile('decryption_key','Databasus anahtarı','databasus','Anahtarsız katalog');
      const interval=field('scan_seconds','Tarama aralığı (sn)',{type:'number',value:300});
      const stable=field('stable_seconds','Dosya bekleme süresi (sn)',{type:'number',value:60});
      interval.min=30; stable.min=0; interval.max=stable.max=86400;
      const recursive=field('recursive','Alt dizinleri tara',{type:'checkbox'});
      for(const input of [decrypt,interval,stable,recursive]) grid.append(input.parentNode);
      fields.append(extra);
      function update() {
        const local=mode.value==='local', mounted=!!ssh.value;
        explanation.textContent=local?'Bu sunucudaki yedek klasörü kullanılır. Alt klasör seçmek istemiyorsanız dizini boş bırakın.':
          'Uzak sunucudaki klasöre salt okunur bir SSH hesabıyla bağlanın.';
        for(const input of [host,port,user]) input.parentNode.hidden=input.disabled=local;
        ssh.parentNode.hidden=local||!state.files.ssh.length;
        ssh.disabled=local;
        picker.hidden=upload.disabled=local||mounted;
        upload.required=!local&&!mounted&&!row.has_upload;
        pin.parentNode.hidden=pin.disabled=local;
        pin.required=!local&&!mounted;
        pin.placeholder=mounted?'Boş bırakırsanız known_hosts kullanılır':'SHA256:…';
        dir.required=!local;
        dir.placeholder=local?'Alt klasör (isteğe bağlı)':'Mutlak uzak dizin';
        fields.dataset.mode=mode.value;
      }
      ssh.onchange=update;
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
  fields.scrollTop=0;
}
async function payload() {
  const fields=new FormData($('editForm'));
  const params={...editing,...Object.fromEntries(fields),enabled:fields.has('enabled')};
  if(fields.has('port')) params.port=Number(params.port);
  if(params.kind==='storage') {
    const file=$('uploadSSH').files[0];
    if(fields.get('mode')==='sftp'&&!params.ssh_key&&file) {
      if(!window.isSecureContext) throw Error('Anahtar yüklemek için HTTPS veya yerel SSH tüneli kullanın.');
      if(!file.size||file.size>32768) throw Error('Özel anahtar dosyası boş veya 32 KB sınırını aşıyor.');
      params.ssh_upload=await file.text();
    }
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
  $('editMessage').textContent=test?'Bağlantı sınanıyor…':'Kaydediliyor…';
  $('saveProfile').disabled=$('probe').disabled=$('cancelEdit').disabled=true;
  try {
    const data=await payload();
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
