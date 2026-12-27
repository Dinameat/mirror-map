/* MirrorMap offline studio. No network calls, storage or photo exports. */
'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const originals = JSON.parse(JSON.stringify(data.garments));
const language = () => document.documentElement.lang;
const msg = (fa,en) => language()==='fa' ? fa : en;
const words = {
  chart:['جدول لباس','Size chart'], export:['خروجی','Export'],profile:['پروفایل بدن','Body profile'],edit:['ویرایش اندازه‌ها','Edit measurements'],
  compare:['مقایسهٔ سایزها','Compare sizes'], details:['بررسی اندازه‌ها','Measurement checks'],
  unit:['سانتی‌متر','Centimetres'],photo:['انتخاب عکس','Choose photo'],guides:['خطوط راهنما','Show guides'],
  calibrate:['تنظیم کادر','Align photo'],reset:['بازنشانی','Reset guides'],remove:['حذف عکس','Remove photo'],
  alignHelp:['خطوط بالای سر و کف پا را تنظیم کن و محور عمودی را وسط بدن قرار بده.','Set the crown and floor lines, then move the vertical axis to the centre of the body.'],
  about:['قواعد آزادی نمونه‌اند. خطوط بدن تخمینی‌اند و تصویر، تن‌خور واقعی لباس را نشان نمی‌دهد.','Sample ease rules. Guides are estimates. The illustration does not simulate garment fit.'],
  shoulder:['سرشانه','Shoulder'],bust:['دور سینه','Bust'],waist:['دور کمر','Waist'],hips:['دور باسن','Hips'],
  inseam:['داخل پا','Inseam'],arm:['طول دست','Arm length'],sleeve:['آستین','Sleeve'],height:['قد','Height'],
  hip:['باسن','Hip'],wrist:['مچ','Wrist'],knee:['زانو','Knee'],ankle:['مچ پا','Ankle'],top_of_head:['بالای سر','Crown'],
  floor_y_px:['کف پا','Floor'],center_x_px:['محور بدن','Centre'],head_top_y_px:['بالای سر','Crown'],
  shirt:['شومیز','Shirt'],trousers:['شلوار','Trousers'],dress:['پیراهن','Dress'],jacket:['کت','Jacket'],
  ok:['مناسب','In range'],tight:['تنگ','Tight'],loose:['آزاد','Loose'],custom:['اندازه‌های من','My measurements'],
  invalid:['برای هر اندازه عددی مثبت تا ۱۰٬۰۰۰ با حداکثر دو رقم اعشار وارد کن.','Enter positive values up to 10,000 with at most two decimal places.'],
  armError:['طول دست باید از ۸۱٫۸٪ قد کمتر باشد.','Arm length must be less than 81.8% of height.'],
  local:['عکس روی همین دستگاه می‌ماند و در خروجی ذخیره نمی‌شود.','The photo stays on this device and is excluded from exports.'],
  photoError:['عکس باز نشد. یک فایل JPG، PNG یا WebP تا ۲۰ مگابایت انتخاب کن.','Choose a valid JPG, PNG or WebP up to 20 MB.'],
  noFit:['نزدیک‌ترین سایز','Closest size'],best:['پیشنهاد','Best size'],close:['بستن','Close']
};
const titles = new Map([['linen shirt',['شومیز کتان','Linen shirt']],['utility jacket',['کت جیب‌دار','Utility jacket']],
  ['wrap dress',['پیراهن چپ‌وراست','Wrap dress']],['wide-leg trousers',['شلوار دمپاگشاد','Wide-leg trousers']]]);
const t = key => Object.hasOwn(words,key) ? msg(...words[key]) : key;
const esc = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const digits = x => String(x).replace(/[۰-۹]/g,c=>c.charCodeAt(0)-1776).replace(/[٠-٩]/g,c=>c.charCodeAt(0)-1632).replace(/[٫,]/g,'.').trim();
const n = value => Number(value).toLocaleString(language(),{useGrouping:false,maximumFractionDigits:2});
const cm = value => n(value)+msg(' سانتی‌متر',' cm');
const photoDefault = (w,h) => ({frame_id:'LOCAL',frame_name:'Local frame',width_px:w,height_px:h,
  head_top_y_px:Math.round(h*.05),floor_y_px:Math.round(h*.95),center_x_px:Math.round(w*.5)});
const sample = {...photoDefault(1000,1280),frame_id:'PLATE',frame_name:'Illustration',head_top_y_px:62,floor_y_px:1218};
let frame = {...sample}, photoUrl='', photoToken=0, focusGuide='', custom=null;
let index = Math.max(0,data.garments.findIndex(g=>g.garment_type==='dress'));
let person = data.profiles[0], current, active, selected;
const choices = new Map();
const pants = data.garments.find(g=>g.garment_type==='trousers');
const fields = ['height','shoulder','arm','bust','waist','hips','inseam'];
const icon = kind => ['shirt','jacket','dress','trousers'].includes(kind)?kind:'other';
function nameOf(g) {
  return titles.has(g.garment_name) ? msg(...titles.get(g.garment_name)) : g.garment_name;
}
function personSelect() {
  $('profile').replaceChildren();
  [...data.profiles,...(custom?[custom]:[])].forEach((p,i)=>{
    const label = p===custom?t('custom'):p.profile_name;
    const dup = data.profiles.filter(q=>p.profile_name===q.profile_name).length>1;
    $('profile').add(new Option(label+(dup?' · '+p.profile_id:''),i,false,p===person));
  });
  $('avatar').textContent=person===custom?'M':person.profile_name.slice(0,1);
}
function langUI(){
  document.querySelectorAll('[data-t]').forEach(el=>el.textContent=t(el.dataset.t));
  $('language').textContent=msg('EN','فارسی');
  $('close').setAttribute('aria-label',t('close'));
  $('language').setAttribute('aria-label',msg('English','فارسی'));
  if(data.garments.some(g=>!titles.has(g.garment_name)))
    document.querySelector('footer span').textContent=msg('خطوط تخمینی‌اند. صحت جدول سایز را بررسی کن.','Estimated guides. Verify the chart before use.');
  personSelect();
  $('wardrobe').replaceChildren();
  data.garments.forEach((g,i)=>{
    const b=document.createElement('button'), type=icon(g.garment_type);
    const short=type!=='other'&&data.garments.filter(x=>x.garment_type===g.garment_type).length===1;
    b.innerHTML='<svg><use href="#i-'+type+'"/></svg><span>'+esc(short?t(type):nameOf(g))+'</span>';
    b.title=nameOf(g);
    b.onclick=()=>{index=i;focusGuide='';render();};
    $('wardrobe').append(b);
  });
  if(photoUrl) sliderUI();
  render();
}
function render(){
  const g=data.garments[index];
  const paired=pants && ['shirt','jacket'].includes(g.garment_type);
  $('pairing').hidden=!paired;
  const items=paired && $('pair').checked?[g,pants]:[g];
  current=MirrorEngine.report(data,person,items,frame,choices);
  active=current.garments[0];
  selected=active.sizes.find(s=>s.size===active.selected_size);
  $('title').textContent=nameOf(g);
  const edited=JSON.stringify(g.sizes)!==JSON.stringify(originals[index].sizes);
  $('model').textContent=g.garment_id;
  $('chart').querySelector('span').textContent=edited?msg('جدول ویرایش‌شده','Edited chart'):t('chart');
  [...$('wardrobe').children].forEach((b,i)=>{
    b.classList.toggle('chosen',index===i);
    b.setAttribute('aria-pressed',String(i===index));
  });
  if(paired){
    $('pairlabel').textContent=msg('بررسی هم‌زمان با ','Also check ')+nameOf(pants);
    const other=current.garments[1];
    $('pairresult').textContent=other?other.selected_size+' · '+(other.status==='fits'?t('ok'):msg('نیاز به اصلاح','Outside range')):'';
    $('pairresult').className=other?.status==='fits'?'ok':'bad';
  }
  const issues=selected.checks.filter(c=>c.verdict!=='ok');
  const fitText=issues.length?msg('این سایز کاملاً مناسب نیست','Outside the target range'):msg('این سایز مناسب است','Within the target range');
  const summary=issues.length?issues.map(c=>{
    const v=cm(Math.abs(c.adjustment_cm));
    return t(c.landmark)+' '+v+' '+(c.adjustment_cm>0?msg('کمتر از حداقل','below minimum'):msg('بیشتر از حداکثر','above maximum'));
  }).join(msg('، ',' · ')):msg('تمام اندازه‌های بررسی‌شده در محدودهٔ مجازند.','Every checked measurement is inside its allowed range.');
  $('fit').classList.toggle('issue',!!issues.length);
  $('fit').innerHTML='<span class="letter" dir="ltr">'+esc(selected.size)+'</span><div><strong>'+fitText+'</strong><p>'+summary+'</p></div>';
  $('best').textContent=t(active.sizes[0].status==='fits'?'best':'noFit')+' · '+active.recommended_size;
  $('best').onclick=()=>{choices.delete(g.garment_id);render();};
  const lastFocus=document.activeElement?.dataset.size;
  $('sizes').replaceChildren();
  g.sizes.forEach(row=>{
    const b=document.createElement('button');
    b.textContent=row.size;
    b.dataset.size=row.size;
    b.classList.toggle('chosen',selected.size===row.size);
    b.setAttribute('aria-pressed',String(selected.size===row.size));
    b.onclick=()=>{choices.set(g.garment_id,row.size);render();};
    $('sizes').append(b);
    if(lastFocus===row.size)b.focus({preventScroll:true});
  });
  const headers=msg(['اندازه','بدن','لباس','آزادی','وضعیت'],['Point','Body','Item','Ease','Fit']);
  $('checks').innerHTML='<table><thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+
    selected.checks.map(c=>{
      const verdict=['inseam','sleeve'].includes(c.landmark) && c.verdict!=='ok'?
        (c.verdict==='tight'?msg('کوتاه','Short'):msg('بلند','Long')):t(c.verdict);
      const target=n(c.min_ease_cm)+'–'+n(c.max_ease_cm);
      return '<tr data-row="'+c.landmark+'"><td><button class="text" data-detail="'+c.landmark+'">'+t(c.landmark)+'</button></td><td>'+n(c.body_cm)+'</td><td>'+n(c.garment_cm)+'</td><td dir="ltr">'+(c.ease_cm>0?'+':'')+n(c.ease_cm)+'</td><td class="'+(c.verdict==='ok'?'ok':'bad')+'">'+verdict+'<br><small dir="ltr">'+target+'</small></td></tr>';
    }).join('')+'</tbody></table>';
  $('explain').textContent=msg('آزادی یعنی اختلاف اندازهٔ لباس و بدن. بازهٔ مجاز زیر هر وضعیت آمده است. برای جزئیات روی نام اندازه بزن.','Ease is garment minus body. The allowed range appears below each verdict. Select a measurement for details.')+
    (items.length>1?msg(' هر لباس جداگانه بررسی می‌شود.',' Each garment is checked independently.'):'');
  $('checks').querySelectorAll('button').forEach(b=>b.onclick=()=>detail(b.dataset.detail));
  if(!photoUrl){
    const scale=Math.min(1.16,Math.max(.84,(person.shoulder_cm/person.height_cm)*1000/226));
    $('figure').innerHTML=plateArt(icon(g.garment_type),items.length>1,scale);
  }
  $('height').textContent=person.height_cm+' cm  /  '+current.placement.px_per_cm+' px/cm';
  paint();
}
function detail(key){
  const c=selected.checks.find(c=>c.landmark===key);
  focusGuide=c.guide||'';paint();
  const low=n(c.min_ease_cm), high=n(c.max_ease_cm);
  const target=msg('آزادی مجاز از '+low+' تا '+high+' سانتی‌متر است.','Allowed ease is '+low+' to '+high+' cm.');
  const change=cm(Math.abs(c.adjustment_cm));
  const help=c.adjustment_cm===0?msg('این اندازه در محدودهٔ مجاز است.','This measurement is in range.'):
    (c.adjustment_cm>0?msg('اندازهٔ لباس باید '+change+' بیشتر باشد تا به حداقل برسد.','The garment needs '+change+' more to reach the lower limit.'):
    msg('اندازهٔ لباس باید '+change+' کمتر باشد تا به حداکثر برسد.','The garment needs '+change+' less to reach the upper limit.'));
  openModal(t(key)+' · '+selected.size,'<p>'+target+'</p><p>'+help+'</p>'+
    (key==='inseam'?'<p>'+msg('قد داخل پای بدن از فاق تا زمین و طول درز شلوار از فاق تا دمپا است. محل فاق روی تصویر مشخص نیست.','Measure crotch to floor on the body and crotch to hem on the trousers. There is no crotch anchor.')+'</p>':''));
}
function resize(){
  const r=$('stage').getBoundingClientRect();
  const scale=Math.min(r.width/frame.width_px,r.height/frame.height_px);
  $('canvas').style.width=frame.width_px*scale+'px';
  $('canvas').style.height=frame.height_px*scale+'px';
}
function paint(){
  const {width_px:w,height_px:h,center_x_px:cx,head_top_y_px:head,floor_y_px:floor}=frame;
  const points=current.placement.points;
  const on=$('guides').checked;
  $('overlay').hidden=!on;
  $('overlay').style.display=on?'block':'none';
  $('labels').hidden=!on;
  $('labels').replaceChildren();
  $('overlay').setAttribute('viewBox','0 0 '+w+' '+h);
  const ink=photoUrl?'#ffffff':'#79455a';
  let lines='';
  const line=(x,y,x2,y2,c,wide=false)=>'<line x1="'+x+'" y1="'+y+'" x2="'+x2+'" y2="'+y2+'" stroke="'+c+'" stroke-width="'+(wide?2:1)+'" vector-effect="non-scaling-stroke" stroke-dasharray="'+(wide?'6 2':'4 4')+'"/>';
  lines+=line(cx,head,cx,floor,ink);
  for (const y of [head,floor])lines+=line(w*.1,y,w*.9,y,ink);
  const shape=Math.min(w,h);
  const pointsByName=Object.fromEntries(points.map(p=>[p.point,p]));
  const half=pointsByName.shoulder_right.x_px-cx;
  const allChecks=current.garments.flatMap(item=>item.sizes.find(s=>s.size===item.selected_size).checks);
  const rows=['shoulder','bust','waist','hip','knee','ankle'];
  if(allChecks.some(c=>c.guide==='wrist')) rows.push('wrist');
  rows.forEach((key,i)=>{
    const p=pointsByName[key];
    if(!p.inside)return;
    const issue=allChecks.some(c=>c.guide===key&&c.verdict!=='ok');
    const active=key===focusGuide;
    const col=active?'#ba3c66':issue?'#ce6c22':ink;
    const right=i%2===0;
    const end=right?w*.91:w*.09;
    const start=key==='shoulder'?cx-half:cx+(right?-1:1)*Math.min(half,w*.18);
    lines+=line(start,p.y_px,end,p.y_px,col,active||issue);
    const dots=key==='shoulder'?[cx-half,cx+half]:[cx];
    for(const x of dots)
      lines+='<circle cx="'+x+'" cy="'+p.y_px+'" r="'+shape*(active?.012:.008)+'" fill="'+(active||issue?col:'#73324b')+'" stroke="white" stroke-width="1.5" vector-effect="non-scaling-stroke"/>';
    const b=document.createElement('button');
    b.textContent=t(key);b.dir=document.documentElement.dir;
    b.style.top=(100*p.y_px/h)+'%';b.style[right?'right':'left']='2%';
    b.className=active?'active':issue?'warning':'';
    b.setAttribute('aria-pressed',String(active));b.dataset.guide=key;
    if(active) b.textContent+=' · '+n(p.height_from_floor_cm)+' '+msg('سم','cm');
    b.title=msg('ارتفاع از کف پا ','Height above floor ')+cm(p.height_from_floor_cm);
    b.onclick=()=>{focusGuide=active?'':key;paint();$('labels').querySelector('[data-guide="'+key+'"]')?.focus({preventScroll:true});};
    $('labels').append(b);
  });
  $('overlay').innerHTML=lines;
  document.querySelectorAll('tr[data-row]').forEach(tr=>tr.classList.toggle('highlight',data.guides[tr.dataset.row]===focusGuide && on));
  $('photoStatus').hidden=!photoUrl;
  $('photoStatus').textContent=current.clipped_points.length?msg('تعداد نقاط خارج از عکس ','Points outside the photo ')+n(current.clipped_points.length):t('local');
  resize();
}
function openModal(title,content){
  $('modalTitle').textContent=title;
  $('modal').innerHTML=content;
  $('dialog').showModal();
}
$('close').onclick=()=>$('dialog').close();
$('dialog').addEventListener('close',()=>{$('modal').replaceChildren();});
$('edit').onclick=()=>{
  openModal(t('edit'),'<p>'+msg('همهٔ اندازه‌ها را به سانتی‌متر وارد کن. این تغییرات فقط تا زمان بستن فایل باقی می‌مانند.','Use centimetres. Edits last until you close or reload this file.')+'</p>'+
    '<form id="measure"><div class="inputs">'+fields.map(k=>'<label>'+t(k)+'<input type="text" inputmode="decimal" id="v_'+k+'" value="'+person[k+'_cm']+'" maxlength="12" required></label>').join('')+
    '</div><p class="bad" role="alert" id="invalid"></p><button class="primary">'+msg('اعمال اندازه‌ها','Apply measurements')+'</button></form>');
  $('measure').onsubmit=e=>{
    e.preventDefault();
    let id='CUSTOM';
    while(data.profiles.some(p=>p.profile_id.toLowerCase()===id.toLowerCase()))id+='_';
    const p={profile_id:id,profile_name:'Custom'};
    for(const k of fields){
      const el=$('v_'+k), s=digits(el.value);
      if(!validCm(s)){
        $('invalid').textContent=t('invalid');el.focus();return;
      }
      p[k+'_cm']=Number(s);
    }
    if(Math.round(p.arm_cm*100)*1000>=Math.round(p.height_cm*100)*818){
      $('invalid').textContent=t('armError');$('v_arm').focus();return;
    }
    custom=person=p;
    choices.clear();focusGuide='';personSelect();render();$('dialog').close();
  };
};
$('profile').onchange=()=>{
  person=data.profiles[Number($('profile').value)]||custom;
  choices.clear();focusGuide='';personSelect();render();
};
$('pair').onchange=render;
$('guides').onchange=paint;
$('language').onclick=()=>{
  const fa=language()!=='fa';
  document.documentElement.lang=fa?'fa':'en';
  document.documentElement.dir=fa?'rtl':'ltr';
  langUI();
};
function sliderUI(){
  const {height_px:h,width_px:w}=frame;
  $('sliders').replaceChildren();
  for(const key of ['head_top_y_px','floor_y_px','center_x_px']){
    const label=document.createElement('label');
    const slider=document.createElement('input'), o=document.createElement('output');
    slider.type='range';slider.id=key;slider.step='1';
    slider.min=key==='center_x_px'?0:key==='head_top_y_px'?-Math.round(h/2):1;
    slider.max=key==='center_x_px'?w:key==='head_top_y_px'?h-1:Math.round(1.5*h);
    slider.value=frame[key];
    slider.oninput=()=>{
      let v=Number(slider.value);
      if(key==='head_top_y_px')v=Math.min(v,frame.floor_y_px-1);
      if(key==='floor_y_px')v=Math.max(v,frame.head_top_y_px+1);
      slider.value=v;frame[key]=v;o.value=v+' px';
      $('guides').checked=true;render();
    };
    o.value=frame[key]+' px';
    label.append(t(key),slider,o);$('sliders').append(label);
  }
}
function setPhoto(url,w,h){
  if(photoUrl)URL.revokeObjectURL(photoUrl);
  photoUrl=url;focusGuide='';
  if(url){
    frame=photoDefault(w,h);$('picture').src=url;sliderUI();
  } else {
    frame={...sample};$('picture').removeAttribute('src');
  }
  $('picture').hidden=!url;
  $('figure').style.display=url?'none':'block';
  $('adjust').hidden=$('align').hidden=!url;
  $('guides').checked=true;$('height').hidden=!!url;
  $('align').setAttribute('aria-expanded',String(!!url));
  $('overlay').style.filter=url?'drop-shadow(0 1px 2px #160715)':'';
  render();
}
$('photoBtn').onclick=()=>$('photo').click();
$('photo').onchange=async()=>{
  const file=$('photo').files[0];
  if(!file)return;
  $('photo').value='';
  const token=++photoToken;
  let url;
  try{
    if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>20*1024*1024)throw Error();
    url=URL.createObjectURL(file);
    const img=new Image();img.src=url;await img.decode();
    if(token!==photoToken){URL.revokeObjectURL(url);return;}
    if(img.naturalWidth<20||img.naturalHeight<20||img.naturalWidth*img.naturalHeight>50000000||
        Math.max(img.naturalWidth,img.naturalHeight)>20000)throw Error();
    setPhoto(url,img.naturalWidth,img.naturalHeight);
  }catch{
    if(url)URL.revokeObjectURL(url);
    if(token===photoToken){$('photoStatus').hidden=false;$('photoStatus').textContent=t('photoError');}
  }
};
$('remove').onclick=()=>{photoToken++;setPhoto('',0,0);};
$('align').onclick=()=>{
  $('adjust').hidden=!$('adjust').hidden;
  $('align').setAttribute('aria-expanded',String(!$('adjust').hidden));
};
$('reset').onclick=()=>{
  frame=photoDefault(frame.width_px,frame.height_px);$('guides').checked=true;
  sliderUI();render();
};
function download(name,content,type){
  const u=URL.createObjectURL(new Blob([content],{type:type+';charset=utf-8'}));
  const a=document.createElement('a');a.href=u;a.download=name;
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(u),15000);
  $('dialog').close();
}
function guideFile(){
  const {width_px:w,height_px:h}=frame;
  const p=current.placement.points;
  const l=p.find(pt=>pt.point==='shoulder_left').x_px,r=p.find(pt=>pt.point==='shoulder_right').x_px;
  const scale=Math.min(w,h)/1000;
  let svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 '+w+' '+h+'"><title>MirrorMap · estimated guides</title>';
  for(const pt of p){
    const x=pt.x_px,y=pt.y_px;
    if(pt.kind==='vertical'){
      svg+='<path d="M'+l+' '+y+'H'+r+'" fill="none" stroke="#7c2d45" stroke-width="'+2*scale+'" stroke-dasharray="'+10*scale+' '+6*scale+'"/>';
      svg+='<text x="'+Math.max(0,Math.min(w-265*scale,r+10*scale))+'" y="'+Math.max(22*scale,y-7*scale)+'" font-size="'+20*scale+'" font-family="sans-serif" fill="#7c2d45">'+pt.point+' '+pt.height_from_floor_cm+' cm</text>';
    }
    svg+='<circle id="'+pt.point+'" cx="'+x+'" cy="'+y+'" r="'+6*scale+'" fill="#7c2d45"/>';
  }
  return svg+'</svg>';
}
function csvProfile(){
  // Use a fixed, formula-safe identifier. Do not copy a personal name to a shareable CSV.
  const keys=['height_cm','shoulder_cm','bust_cm','waist_cm','hips_cm','inseam_cm','arm_cm'];
  return 'profile_id,profile_name,'+keys.join(',')+'\r\nCUSTOM,Custom,'+keys.map(k=>person[k]).join(',')+'\r\n';
}
$('export').onclick=()=>{
  const items=[['JSON',msg('گزارش سایزها و مختصات','Fit report and coordinates')],
    ['SVG',msg('خطوط راهنمای شفاف','Transparent landmark guides')],['CSV',msg('اندازه‌های بدن','Body measurements')],['Chart',msg('جدول اندازه‌های لباس','Garment size chart')]];
  openModal(t('export'),'<p>'+t('local')+' '+msg('گزارش و جدول شامل اندازه‌های بدن هستند.','The report and table include body measurements.')+'</p>'+
    items.map(([id,label])=>'<button class="download" id="save'+id+'">'+label+'<b>'+(id==='Chart'?'CSV':id)+' ↓</b></button>').join(''));
  $('saveJSON').onclick=()=>download('MirrorMap-report.json',JSON.stringify(current,null,2),'application/json');
  $('saveSVG').onclick=()=>download('MirrorMap-guides.svg',guideFile(),'image/svg+xml');
  $('saveChart').onclick=()=>download('garment_sizes.csv',csvChart(),'text/csv');
  $('saveCSV').onclick=()=>download('body_profiles.csv',csvProfile(),'text/csv');
};
$('chart').onclick=()=>{
  const garment=data.garments[index];
  const keys=Object.keys(garment.rules);
  openModal(nameOf(garment),'<p>'+msg('اندازه‌های نهایی لباس را به سانتی‌متر وارد کن. برای سینه، کمر و باسن دور کامل را بنویس. برای نگهداری تغییرات، از منوی خروجی جدول لباس را ذخیره کن.','Enter finished garment measurements in cm. Use full circumferences for bust, waist and hips. Export the garment CSV to keep your changes.')+'</p>'+
    '<form id="chartForm"><div class="chartWrap"><table class="chartTable"><thead><tr><th>'+msg('سایز','Size')+'</th>'+keys.map(k=>'<th>'+t(k)+'</th>').join('')+'</tr></thead><tbody>'+
    garment.sizes.map((row,i)=>'<tr><td dir="ltr">'+esc(row.size)+'</td>'+keys.map(k=>'<td><input inputmode="decimal" maxlength="12" required aria-label="'+esc(row.size)+' '+t(k)+'" id="chart_'+i+'_'+k+'" value="'+row.measurements[k]+'"></td>').join('')+'</tr>').join('')+
    '</tbody></table></div><button id="restore" type="button" class="text">'+msg('بازگرداندن جدول اولیه','Restore original chart')+'</button><p class="bad" role="alert" id="invalid"></p><button class="primary">'+msg('اعمال و محاسبهٔ دوباره','Apply and recalculate')+'</button></form>');
  $('restore').onclick=()=>originals[index].sizes.forEach((row,i)=>{
    for(const k of keys)$('chart_'+i+'_'+k).value=row.measurements[k];
  });
  $('chartForm').onsubmit=e=>{
    e.preventDefault();
    const updated=[];
    for(const [i,row] of garment.sizes.entries()){
      const measurements={};
      for(const k of keys){
        const el=$('chart_'+i+'_'+k), s=digits(el.value);
        if(!validCm(s)){
          $('invalid').textContent=t('invalid');el.focus();return;
        }
        measurements[k]=Number(s);
      }
      updated.push({size:row.size,measurements});
    }
    garment.sizes=updated;choices.delete(garment.garment_id);focusGuide='';render();$('dialog').close();
  };
};
function validCm(s){return /^\d+(?:\.\d{1,2})?$/.test(s)&&Number(s)>0&&Number(s)<=10000;}
function csvChart(){
  const columns=['bust','waist','hips','shoulder','sleeve','inseam'];
  const quoted=value=>{
    const v=String(value);
    return '"'+(/^[=+@\-\t\r]/.test(v)?"'":"")+v.replace(/"/g,'""')+'"';
  };
  const rows=['garment_id,garment_name,garment_type,size,'+columns.map(k=>k+'_cm').join(',')];
  for(const g of data.garments)for(const row of g.sizes){
    rows.push([g.garment_id,g.garment_name,g.garment_type,row.size].map(quoted)
      .concat(columns.map(k=>row.measurements[k]??'')).join(','));
  }
  return rows.join('\r\n')+'\r\n';
}
new ResizeObserver(resize).observe($('stage'));
langUI();
