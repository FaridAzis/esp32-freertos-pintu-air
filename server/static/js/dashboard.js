'use strict';
const el = id => document.getElementById(id);
const tampil = (id, teks) => { if (el(id)) el(id).textContent = teks; };
const monitoring = document.body.dataset.page === 'monitoring';
const pct = n => Number(n).toLocaleString('id-ID',{minimumFractionDigits:1,maximumFractionDigits:1,useGrouping:false})+'%';
const jam = n => new Date(n*1000).toLocaleTimeString('id-ID',{hour12:false});
const posisi = n => ({0:'Tertutup',45:'Terbuka sebagian',90:'Terbuka penuh'})[n];
const bukaan = n => Math.round(n/90*100)+'%';
function koneksi(klass, teks, pesan='') {
  el('koneksi').className='connection '+klass;
  tampil('koneksiTeks',teks); tampil('dataNotice',pesan); el('dataNotice').hidden=!pesan;
}
function grafik(riwayat) {
  const pts = riwayat.map((x,i)=>[54+i*448/Math.max(1,riwayat.length-1),192-x.adc/4095*168]);
  const points=pts.map(p=>p.join(',')).join(' '), akhir=pts.at(-1);
  el('grafik').setAttribute('points',points);
  el('area').setAttribute('points',pts.length>1?`54,192 ${points} 502,192`:'');
  el('kosong').setAttribute('visibility',akhir?'hidden':'visible');
  el('titikAkhir').setAttribute('visibility',akhir?'visible':'hidden');
  if(akhir){el('titikAkhir').setAttribute('cx',akhir[0]);el('titikAkhir').setAttribute('cy',akhir[1]);}
  tampil('awal',riwayat.length?jam(riwayat[0].waktu):'—');
  tampil('akhir',riwayat.length>1?jam(riwayat.at(-1).waktu):'—');
}
function monitor(data) {
  const t=data.terbaru, h=t?t.adc/4095*168:0;
  el('air').setAttribute('y',192-h);el('air').setAttribute('height',h);
  el('gate').setAttribute('visibility',t?'visible':'hidden');
  el('gate').setAttribute('transform',`rotate(${t?t.target_servo:0} 340 192)`);
  tampil('persen',t?pct(t.persen):'—'); tampil('waterVisual',t?pct(t.persen):'—');
  el('bar').style.width=t?t.persen+'%':'0%';
  tampil('angka',t?`ADC ${t.adc} / 4095`:'ADC — / 4095');
  tampil('status',t?({NORMAL:'Normal',WASPADA:'Waspada',BAHAYA:'Bahaya'})[t.status]:'—');
  el('status').className='value status-value '+(t?t.status.toLowerCase():'');
  tampil('rentang',t?({NORMAL:'ADC 0–1399',WASPADA:'ADC 1400–2799',BAHAYA:'ADC 2800–4095'})[t.status]:'Menunggu data');
  tampil('servo',t?bukaan(t.target_servo):'—'); tampil('angleVisual',t?bukaan(t.target_servo):'—');
  tampil('servoDetail',t?`${posisi(t.target_servo)} · ${t.target_servo}°`:'Menunggu perintah');
  tampil('gateText',t?posisi(t.target_servo):'Menunggu data');
  tampil('rata',data.riwayat.length?pct(data.riwayat.reduce((s,x)=>s+x.adc,0)/data.riwayat.length/4095*100):'—');
  tampil('sampel',`${data.riwayat.length} data tersimpan`);
  tampil('led',t?t.led_terakhir:'—');
  for(const warna of ['Hijau','Kuning','Merah'])el('lamp'+warna).classList.toggle('active',!!t&&warna.toUpperCase()===t.led_terakhir);
  for(const status of ['NORMAL','WASPADA','BAHAYA'])el('mode'+status).classList.toggle('current',!!t&&t.status===status);
  grafik(data.riwayat);
}
function jalurData(t, serverGagal=false){
  const segar = !serverGagal && !!t && t.umur_detik <= 5;
  const terlambat = serverGagal || (!!t && !segar);
  for (const id of ['networkPath','networkLabel']) {
    el(id).classList.toggle('received',segar);
    el(id).classList.toggle('delayed',terlambat);
  }
  tampil('networkLabel',serverGagal?'Server tidak tersedia':segar?'Data diterima':t?'Data terlambat':'Menunggu data');
}
function antrean(data){
  const t=data.terbaru;
  jalurData(t);
  for(let i=1;i<=2;i++) {
    const n=t?.queue?.[i-1]??null;
    tampil('q'+i,`${n??'—'} / 1`);
    el('b'+i).style.width=n===1?'100%':'0%';
    tampil('qs'+i,n===1?'Berisi pesan':n===0?'Kosong saat dicatat':'Belum ada data');
  }
  tampil('nomorLast',t?'#'+t.nomor:'—');
  tampil('jumlahHttp',data.riwayat.length);
  el('taskHttp').classList.toggle('queue-live',!!t&&t.umur_detik<=5);
}
async function refresh(){
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),3500);
  try{
    const respons=await fetch('/api/data',{cache:'no-store',signal:controller.signal});
    if(!respons.ok)throw Error('HTTP gagal');
    const data=await respons.json(),t=data.terbaru;
    if(!t){koneksi('','Menunggu data','Belum ada data dari ESP32.');tampil('waktu','—');}
    else{const stale=t.umur_detik>5;koneksi(stale?'stale':'online',stale?'Data terlambat':'Data diterima',stale?'Tidak ada data baru lebih dari 5 detik. Menampilkan data terakhir.':'');tampil('waktu',jam(t.waktu));}
    if(monitoring)monitor(data);else antrean(data);
  }catch(e){if(!monitoring){jalurData(null,true);el('taskHttp').classList.remove('queue-live');}koneksi('offline','Server tidak tersedia','Server tidak dapat diakses. Data yang tampil adalah data terakhir, jika ada.');}
  finally{clearTimeout(timeout);setTimeout(refresh,1000);}
}
refresh();
