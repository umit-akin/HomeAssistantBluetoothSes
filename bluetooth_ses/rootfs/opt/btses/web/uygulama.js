'use strict';
// Cihaz adları dışarıdan gelir: hiçbir metin innerHTML ile basılmaz, hep textContent kullanılır.
const $=s=>document.querySelector(s);
const YOLLAR={
 hoparlor:'M12 12a3 3 0 1 0 0 6 3 3 0 0 0 0-6m0 8a5 5 0 1 1 0-10 5 5 0 0 1 0 10m0-16a2 2 0 1 1 0 4 2 2 0 0 1 0-4m5-2H7a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2',
 kulaklik:'M12 1a9 9 0 0 0-9 9v7a3 3 0 0 0 3 3h3v-8H5v-2a7 7 0 1 1 14 0v2h-4v8h3a3 3 0 0 0 3-3v-7a9 9 0 0 0-9-9',
 diger:'M17.71 7.71 12 2h-1v7.59L6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 11 14.41V22h1l5.71-5.71-4.3-4.29zM13 5.83l1.88 1.88L13 9.59zm1.88 10.46L13 18.17v-3.76z',
 cikis:'M14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.84-5 6.7v2.07c4-.91 7-4.49 7-8.77s-3-7.86-7-8.77M16.5 12A4.5 4.5 0 0 0 14 7.97V16a4.47 4.47 0 0 0 2.5-4M3 9v6h4l5 5V4L7 9z'};
let durum=null,dil='tr',izler={},surukle=0,zaman=0,odakZaman=0;
document.addEventListener('focusin',()=>odakZaman=Date.now());
const m=(k,...a)=>(METINLER[dil][k]??k).replace(/\{(\d)\}/g,(_,i)=>a[i]??'');
const hataMetni=(kod,ayrinti)=>(METINLER[dil]['h_'+kod]??kod)+(ayrinti&&['bluetooth_hatasi','ses_hatasi','supervisor_hatasi'].includes(kod)?` (${ayrinti})`:'');

function el(ad,ozellik={},...cocuk){
 const e=document.createElement(ad);
 for(const [k,v] of Object.entries(ozellik)){
  if(v===undefined||v===null||v===false)continue;
  if(k==='sinif')e.className=v;else if(k.startsWith('on'))e.addEventListener(k.slice(2),v);
  else if(k in e&&k!=='list')e[k]=v;else e.setAttribute(k,v);
 }
 e.append(...cocuk.flat().filter(c=>c!==null&&c!==undefined&&c!==false&&c!==''));
 return e;
}
function simge(ad,acik){
 const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
 s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');p.setAttribute('d',YOLLAR[ad]||YOLLAR.diger);s.append(p);
 return el('span',{sinif:'simge'+(acik?' acik':'')},s);
}
function bildir(metin){const b=$('#bildirim');b.textContent=metin;b.hidden=false;clearTimeout(bildir.t);bildir.t=setTimeout(()=>b.hidden=true,6000)}

async function gonder(yol,veri){
 try{
  const y=await fetch('api/'+yol,{method:'POST',headers:{'Content-Type':'application/json','X-Btses':'1'},body:JSON.stringify(veri)});
  const c=await y.json().catch(()=>({hata:'ic_hata'}));
  if(!y.ok){bildir(hataMetni(c.hata,c.ayrinti));return false}
  return true;
 }catch{bildir(m('baglanti_yok'));return false}
 finally{oku()}
}
function sor(baslik,metin,{girdi,dugme}={}){
 const d=$('#onay'),g=$('#onay-girdi');
 $('#onay-baslik').textContent=baslik;$('#onay-metin').textContent=metin||'';$('#onay-evet').textContent=dugme||m('evet');
 g.hidden=girdi===undefined;g.value=girdi??'';g.setAttribute('aria-label',baslik);
 d.returnValue='';d.showModal();if(girdi!==undefined)g.select();
 return new Promise(r=>d.addEventListener('close',()=>r(d.returnValue==='evet'?(girdi===undefined?true:g.value.trim()):false),{once:true}));
}
// Enter tuşu formdaki ilk düğmeyi (Vazgeç) değil, onayı çalıştırsın.
$('#onay-girdi').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('#onay').close('evet')}});

function kaydirici(deger,ad,kaydet,odak){
 const o=el('output',{},deger+'%');
 const g=el('input',{type:'range',min:0,max:100,step:1,'aria-label':ad,'data-odak':odak,
  oninput:()=>{surukle=Date.now();o.textContent=g.value+'%'},
  onchange:()=>{surukle=0;kaydet(+g.value)}});
 g.value=deger;
 return el('div',{sinif:'sesayar'},g,o);
}
// Yalnızca verisi değişen bölümü yeniden çizer; açık liste ve odak bozulmaz.
function ciz(id,veri,uret){
 const iz=dil+JSON.stringify(veri),kap=$('#'+id);
 if(izler[id]===iz)return;
 if(kap.contains(document.activeElement)&&document.activeElement.tagName==='SELECT'&&Date.now()-odakZaman<20000)return;
 const odak=kap.contains(document.activeElement)?document.activeElement.dataset.odak:null;
 izler[id]=iz;kap.replaceChildren(...uret(veri));
 if(odak)[...kap.querySelectorAll('[data-odak]')].find(e=>e.dataset.odak===odak)?.focus();
}
function dugme(metin,tikla,{sinif,pasif,odak}={}){
 const b=el('button',{type:'button',sinif,disabled:!!pasif,onclick:tikla},metin);if(odak)b.dataset.odak=odak;return b;
}
const bos=k=>[el('p',{sinif:'ipucu'},m(k))];

function cihazSatiri(c,cikis){
 const is=v=>gonder('cihaz',{mac:c.mac,islem:v}),mesgul=!!c.islem;
 const alt=[c.islem?m('i_'+c.islem):m(c.bagli?'bagli':'bagli_degil')];
 if(c.bagli&&c.pil!=null)alt.push(`${m('pil')} ${String(c.pil).replace('%','').trim()}%`);
 if(c.bagli&&c.kodek)alt.push(c.kodek.toUpperCase());
 alt.push(c.mac);
 return el('div',{sinif:'satir'},
  el('div',{sinif:'ust'},simge(c.tur,c.bagli),el('div',{sinif:'govde'},el('div',{sinif:'ad'},c.ad),el('div',{sinif:'alt'},alt.join(' · '))),
   c.bagli?dugme(m('kes'),()=>is('kes'),{pasif:mesgul,odak:'b'+c.mac}):dugme(m('baglan'),()=>is('baglan'),{sinif:'ana',pasif:mesgul,odak:'b'+c.mac})),
  c.hata?el('p',{sinif:'kotu'},hataMetni(c.hata,c.ayrinti)):null,
  el('div',{sinif:'dugmeler'},
   cikis?dugme(m('dene'),()=>gonder('cikis',{ad:cikis.ad,dene:true}),{odak:'d'+c.mac}):null,
   cikis&&!cikis.varsayilan?dugme(m('varsayilan_yap'),()=>gonder('cikis',{ad:cikis.ad,varsayilan:true}),{odak:'v'+c.mac}):null,
   dugme(m('adlandir'),async()=>{const ad=await sor(m('o_ad'),'',{girdi:c.ad,dugme:m('kaydet')});if(ad)gonder('cihaz-ayar',{mac:c.mac,ad})},{odak:'a'+c.mac}),
   dugme(m('unut'),async()=>{if(await sor(m('o_unut',c.ad),m('o_unut_m'),{dugme:m('unut')}))is('unut')},{sinif:'sil',pasif:mesgul,odak:'u'+c.mac})),
  c.bagli&&c.profiller.length>1?el('label',{sinif:'secenek'},m('profil'),(()=>{
   const s=el('select',{onchange:()=>{s.blur();gonder('cikis',{kart:c.kart,profil:s.value})}},c.profiller.map(p=>el('option',{value:p.ad},p.aciklama)));s.value=c.profil;return s})()):null,
  el('label',{sinif:'secenek'},el('input',{type:'checkbox',checked:c.otomatik,'data-odak':'o'+c.mac,onchange:e=>gonder('cihaz-ayar',{mac:c.mac,otomatik:e.target.checked})}),m('otomatik_baglan')));
}
function bulunanSatiri(c){
 return el('div',{sinif:'satir'},el('div',{sinif:'ust'},simge(c.tur),
  el('div',{sinif:'govde'},el('div',{sinif:'ad'},c.ad),el('div',{sinif:'alt'},c.islem?m('i_'+c.islem):[c.mac,c.cubuk].filter(Boolean).join(' · '))),
  dugme(m('eslestir'),()=>gonder('cihaz',{mac:c.mac,islem:'eslestir'}),{sinif:'ana',pasif:!!c.islem,odak:'e'+c.mac})),
  c.hata?el('p',{sinif:'kotu'},hataMetni(c.hata,c.ayrinti)):null);
}
function cikisSatiri(c){
 return el('div',{sinif:'satir'},
  el('div',{sinif:'ust'},simge(c.mac?'hoparlor':'cikis',c.varsayilan),
   el('div',{sinif:'govde'},el('div',{sinif:'ad'},c.bos?m('yok_cikis'):c.aciklama),el('div',{sinif:'alt'},c.varsayilan?m('varsayilan'):'')),
   c.varsayilan?null:dugme(m('varsayilan_yap'),()=>gonder('cikis',{ad:c.ad,varsayilan:true}),{odak:'v'+c.ad})),
  c.bos?null:kaydirici(c.yuzde,`${m('ses')}: ${c.aciklama}`,v=>gonder('cikis',{ad:c.ad,yuzde:v}),'y'+c.ad),
  c.bos?null:el('div',{sinif:'dugmeler'},dugme(m('dene'),()=>gonder('cikis',{ad:c.ad,dene:true}),{odak:'d'+c.ad}),
   dugme(m(c.sessiz?'sesi_ac':'sessiz'),()=>gonder('cikis',{ad:c.ad,sessiz:!c.sessiz}),{odak:'s'+c.ad})));
}
function hedefler(d){
 const l=d.cihazlar.filter(c=>c.ses).map(c=>[c.cikis,c.bagli?c.ad:`${c.ad} (${m('kapali_cihaz')})`]);
 for(const c of d.ses.cikislar)if(!c.mac&&!c.bos)l.push([c.ad,c.aciklama]);
 return l;
}
function uygulamaSatiri(u,liste){
 const s=el('select',{'aria-label':u.ad,'data-odak':'k'+u.slug,onchange:()=>{const v=s.value;s.blur();gonder('kural',{slug:u.slug,cikis:v==='-'?null:v==='*'?'':v})}},
  el('option',{value:'-'},m('kural_yok')),el('option',{value:'*'},m('kural_varsayilan')),liste.map(([v,t])=>el('option',{value:v},t)),
  u.kural&&!liste.some(([v])=>v===u.kural)?el('option',{value:u.kural},`${u.kural} (${m('kapali_cihaz')})`):null);
 s.value=u.kural===null?'-':u.kural===''?'*':u.kural;
 return el('div',{sinif:'satir uyg'},el('div',{},el('div',{sinif:'ad'},u.ad),el('div',{sinif:'alt'+(u.caliyor?' iyi':'')},m(u.yenileniyor?'yenileniyor':u.caliyor?'caliyor':u.calisiyor?'calisiyor':'durmus'))),s,
  u.sabit_cikis?el('div',{sinif:'alt'},el('span',{sinif:u.sabit_kayip?'kotu':'uyari'},m(u.sabit_kayip?'sabit_kayip':'sabit_uyari',u.sabit_cikis)),
   el('div',{},dugme(m('serbest'),async()=>{if(await sor(m('o_serbest',u.ad),m('o_serbest_m'),{dugme:m('serbest')}))gonder('kural',{slug:u.slug,serbest:true})},{sinif:'duz',pasif:u.yenileniyor,odak:'f'+u.slug}))):null);
}
function akisSatiri(a,liste){
 const s=a.uygulama?null:el('select',{'aria-label':a.ad,onchange:()=>{const v=s.value;s.blur();gonder('akis',{id:a.id,cikis:v})}},liste.map(c=>el('option',{value:c.ad},c.aciklama)));
 if(s)s.value=a.cikis;
 const c=liste.find(x=>x.ad===a.cikis);
 return el('div',{sinif:'satir'},el('div',{sinif:'ust'},el('div',{sinif:'govde'},el('div',{sinif:'ad'},a.uygulama||a.ad||'?'),
  el('div',{sinif:'alt'},[a.duraklatildi?m('duraklatildi'):'',a.parca,'→ '+(c?(c.bos?m('yok_cikis'):c.aciklama):a.cikis)].filter(Boolean).join(' · '))),s),
  kaydirici(a.yuzde,`${m('ses')}: ${a.uygulama||a.ad}`,v=>gonder('akis',{id:a.id,yuzde:v}),'y'+a.id));
}
function rozetler(d){
 const r=[],ek=(t,s)=>r.push(el('span',{sinif:'rozet '+(s||'')},t)),a=d.adaptor;
 if(!a)ek(m('adaptor_yok_r'),'kotu');else ek(a.acik?(a.donanim||a.hci):m('adaptor_kapali_r'),a.acik?'iyi':'kotu');
 if(d.ses.yenileniyor)ek(m('ses_yenileniyor_r'),'uyari');else if(!d.ses.hazir)ek(m('ses_yok_r'),'kotu');
 if(d.mqtt.durum!=='kapali')ek('MQTT: '+m('mqtt_'+d.mqtt.durum),d.mqtt.durum==='bagli'?'iyi':'uyari');
 return r;
}
const SURELER=[15,30,60,120,300];
function gelistirici(d){
 const a=d.adaptor,sec=(id,secenekler,deger)=>{const s=$(id);if(document.activeElement===s)return;
  s.replaceChildren(...secenekler.map(([v,t])=>el('option',{value:v},t)));s.value=deger};
 sec('#a-adaptor',[['',m('otomatik')],...d.adaptorler.map(x=>[x.mac,`${x.donanim||x.ad} (${x.hci}, ${m(x.usb?'usb':'dahili')})`])],d.ayarlar.adaptor);
 sec('#a-tekrar',SURELER.map(s=>[s,s<60?m('sn',s):m('dk',s/60)]),d.ayarlar.tekrar_sn);
 if(document.activeElement!==$('#a-dil'))$('#a-dil').value=d.ayarlar.dil;
 $('#a-mqtt').checked=d.ayarlar.mqtt;
 $('#b-bt').textContent=m(a&&!a.acik?'bt_ac':'bt_kapat');$('#b-bt').disabled=!a;$('#b-ses').disabled=d.ses.yenileniyor;
 ciz('bilgi',[d.surum,a,d.ses.hazir,d.ses.surum,d.mqtt,d.cihazlar.map(c=>c.kodek)],()=>[
  [m('b_surum'),d.surum],[m('b_donanim'),a?`${a.donanim||a.ad} · ${a.hci}`:'-'],[m('b_adres'),a?a.mac:'-'],
  [m('b_profil'),m(a&&a.ses_hazir?'hazir':'hazir_degil')],[m('b_pulse'),d.ses.hazir?d.ses.surum:'-'],
  [m('b_mqtt'),m('mqtt_'+d.mqtt.durum)+(d.mqtt.hata?` (${hataMetni(d.mqtt.hata)})`:'')],
  [m('b_kodek'),[...new Set(d.cihazlar.map(c=>c.kodek).filter(Boolean))].join(', ')||'-']
 ].map(([k,v])=>el('div',{},el('dt',{},k),el('dd',{},v))));
}
function dilUygula(d){
 const yeni=d.ayarlar.dil||((navigator.language||'').toLowerCase().startsWith('tr')?'tr':'en');
 if(yeni===dil&&dilUygula.oldu)return;
 dil=yeni;dilUygula.oldu=true;document.documentElement.lang=dil;
 document.querySelectorAll('[data-m]').forEach(e=>e.textContent=m(e.dataset.m));
}
const cubukSayisi=s=>s==null?'':'▂▄▆█'.slice(0,s>-60?4:s>-70?3:s>-80?2:1);
function goster(d){
 durum=d;dilUygula(d);
 $('#rozetler').replaceChildren(...rozetler(d));
 $('#tara').textContent=d.tarama?`${m('durdur')} (${d.tarama})`:m('tara');$('#tara').disabled=!d.adaptor||!d.adaptor.acik;$('#cubuk').hidden=!d.tarama;
 if(!surukle||Date.now()-surukle>8000){
  const cik=Object.fromEntries(d.ses.cikislar.filter(c=>c.mac).map(c=>[c.mac,c]));
  ciz('cihazlar',[d.cihazlar.map(({sinyal,yeni,...c})=>c),Object.values(cik).map(c=>[c.ad,c.varsayilan]),d.adaptor?.ses_hazir],()=>[
   ...(d.adaptor?.acik&&!d.adaptor.ses_hazir?[el('p',{sinif:'uyari'},m('ses_hazir_degil'))]:[]),
   ...(d.cihazlar.length?d.cihazlar.map(c=>cihazSatiri(c,cik[c.mac])):bos('bos_cihaz'))]);
  const hepsi=$('#hepsi').checked;
  const b=d.bulunan.filter(c=>hepsi||c.ses||c.islem||c.hata).map(({sinyal,yeni,...c})=>({...c,cubuk:cubukSayisi(sinyal)}));
  ciz('bulunan',[b,!!d.tarama],()=>b.length?b.map(bulunanSatiri):d.tarama?[]:bos('bos_bulunan'));
  ciz('cikislar',d.ses.cikislar.map(({durum:_,...c})=>c),l=>l.length?l.map(cikisSatiri):bos('bos_cikis'));
  $('#otomatik-cikis').hidden=!d.ses.tercih;
  const h=hedefler(d);
  ciz('uygulamalar',[d.uygulamalar,h,d.uygulama_hatasi],()=>d.uygulama_hatasi?[el('p',{sinif:'kotu'},hataMetni(d.uygulama_hatasi))]:d.uygulamalar.length?d.uygulamalar.map(u=>uygulamaSatiri(u,h)):bos('bos_uygulama'));
  ciz('akislar',[d.akislar,d.ses.cikislar.map(c=>[c.ad,c.aciklama])],()=>d.akislar.length?d.akislar.map(a=>akisSatiri(a,d.ses.cikislar)):bos('bos_akis'));
 }
 gelistirici(d);
}
async function gunlukOku(){
 const l=await(await fetch('api/gunluk')).json(),p=$('#gunluk'),altta=p.scrollHeight-p.scrollTop-p.clientHeight<30;
 const t=l.map(s=>`${new Date(s.z*1000).toLocaleTimeString(dil)}  ${s.s}  ${s.m}`).join('\n');
 if(p.textContent!==t){p.textContent=t;if(altta)p.scrollTop=p.scrollHeight}
}
async function oku(){
 clearTimeout(zaman);const sira=oku.sira=(oku.sira||0)+1;let hizli=false;
 try{
  const y=await fetch('api/durum');if(!y.ok)throw 0;const d=await y.json();
  if(sira!==oku.sira)return;
  goster(d);hizli=d.tarama||[...d.cihazlar,...d.bulunan].some(c=>c.islem)||d.uygulamalar.some(u=>u.yenileniyor);
  if($('#k-gelistirici').open)await gunlukOku();
 }catch(e){if(e)console.error(e);bildir(METINLER[dil].baglanti_yok)}
 if(sira===oku.sira&&!document.hidden)zaman=setTimeout(oku,hizli?1200:3500);
}
$('#tara').onclick=()=>gonder('tarama',{acik:!durum?.tarama,hepsi:$('#hepsi').checked});
$('#hepsi').onchange=()=>durum&&goster(durum);
$('#otomatik-cikis').onclick=()=>gonder('cikis',{varsayilan:false});
$('#a-adaptor').onchange=e=>{const v=e.target.value;e.target.blur();gonder('ayar',{adaptor:v})};
$('#a-tekrar').onchange=e=>{const v=+e.target.value;e.target.blur();gonder('ayar',{tekrar_sn:v})};
$('#a-dil').onchange=e=>{const v=e.target.value;e.target.blur();gonder('ayar',{dil:v})};
$('#a-mqtt').onchange=e=>gonder('ayar',{mqtt:e.target.checked});
$('#b-ses').onclick=async()=>{if(await sor(m('o_ses'),m('o_ses_m')))gonder('bakim',{islem:'ses_yeniden'})};
$('#b-bt').onclick=async()=>{
 if(!durum.adaptor.acik)gonder('bakim',{islem:'bluetooth_ac'});
 else if(await sor(m('o_bt'),m('o_bt_m')))gonder('bakim',{islem:'bluetooth_kapat'})};
$('#b-tani').onclick=async()=>{
 try{const b=await(await fetch('api/tani')).blob(),u=URL.createObjectURL(b);el('a',{href:u,download:'bluetooth-ses-tani.json'}).click();setTimeout(()=>URL.revokeObjectURL(u),5000)}
 catch{bildir(m('baglanti_yok'))}};
$('#b-kopyala').onclick=async()=>{
 const p=$('#gunluk');
 try{await navigator.clipboard.writeText(p.textContent)}
 catch{const s=getSelection();s.removeAllRanges();const r=document.createRange();r.selectNodeContents(p);s.addRange(r);document.execCommand('copy')} // http adreslerinde pano API'si yok
 bildir(m('kopyalandi'))};
$('#k-gelistirici').ontoggle=e=>{if(e.target.open)gunlukOku().catch(()=>{})};
document.addEventListener('visibilitychange',()=>{if(!document.hidden)oku()});
oku();
