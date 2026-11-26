# מרכז האישורים - clients/<לקוח>/hub/approvals.html (בקשת מתן 08/11/2026): כל מה שמחכה למתן במקום אחד.
# מעטפת סטטית; הנתונים חיים מ-GET /api/approvals אחרי כניסה (hub_server/server.py). התשובות דרך אותן נקודות קצה
# של חדר הצוות והסטודיו: POST /api/asks (בקשות של הסוכנים) ו-POST /api/studio/week ("לתזמון" לחבילת שבוע).
# שום דבר שעולה כסף לא מאושר מכאן: בקשה מסוג paid - רק "להעביר לאיתן במק" או "לא עכשיו", כמו בחדר הצוות.
# "לבצע" (מ-18/11/2026, docs/eitan-actions.md): בקשות פעולה של איתן - פרסום דף נחיתה ויצירת מודעות מושהות. הכרטיס מראה את
# ה-dry-run שהמק הריץ; "לאשר ולבצע" (POST /api/actions, רק בכניסה עם המייל) - והמק מבצע דרך הכלי הנעול.
# הדפים הקיימים לא משתנים. החלון של התצוגה המקדימה כאן הוא העתק מצומצם של זה שבסטודיו (studio_page.py).

import datetime as dt

import control_page
import hub_theme

CSS = control_page.CSS + """
.head{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;padding-block:22px 6px}.head h1{font-size:30px;font-weight:900}
.say{font-size:18px;color:var(--soft);margin-block-end:18px}.say b{color:var(--accent)}
.sec{margin-block-end:22px}.sec>h2{font-size:17px;font-weight:800;margin-block-end:10px;display:flex;gap:8px;align-items:center}
.sec>h2 .n{font-size:13px;font-weight:700;color:var(--on-accent);background:var(--accent);border-radius:999px;padding:2px 9px}
.sec>p.empty{color:var(--muted);font-size:14px}
.card{padding:16px 18px;display:grid;gap:10px;margin-block-end:12px}
.card h3{font-size:16px;font-weight:800;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.card .who{font-size:13px;color:var(--muted);font-weight:500}
.card .body{font-size:15px;color:var(--soft);white-space:pre-wrap;overflow-wrap:anywhere}
.card textarea{inline-size:100%;min-block-size:70px;border-radius:12px;border:1px solid var(--edge);background:rgba(0,0,0,.25);color:var(--ink);padding:10px 12px;font:inherit;font-size:15px}
.card .acts{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.card .msg{font-size:13px;color:var(--muted)}.card .err{color:var(--a700)}
.card.paid{border-color:rgba(255,159,28,.5)}.card.week{border-color:rgba(255,159,28,.45)}.card.act{border-color:rgba(46,196,201,.5)}
.card .sum{font-size:16px;font-weight:700;overflow-wrap:anywhere}.card .sum a{color:var(--brand)}
.card .tag{font-size:12px;font-weight:700;border:1px solid var(--edge);border-radius:999px;padding:2px 10px;color:var(--soft)}
.card details{font-size:14px;color:var(--soft)}.card summary{cursor:pointer;color:var(--muted);font-size:13px}
.card pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.55 ui-monospace,Menlo,monospace;background:rgba(0,0,0,.25);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-block-start:8px;direction:rtl;text-align:start}
.card .warn{list-style:none;display:grid;gap:4px;font-size:14px;color:var(--accent)}
.items{display:grid;gap:12px}.item{border-block-start:1px solid var(--line);padding-block-start:10px;display:grid;gap:6px}
.item b{font-size:15px}.item p{font-size:14px;color:var(--soft)}
.opts{display:flex;flex-wrap:wrap;gap:6px}.opts button{border:1px solid var(--edge);background:transparent;color:var(--ink);border-radius:999px;padding:7px 14px;font:inherit;font-size:14px;cursor:pointer}
.opts button[aria-pressed=true]{background:var(--brand);color:#0B1418;border-color:var(--brand);font-weight:700}
.wl{list-style:none;display:grid;gap:3px;font-size:14px;color:var(--soft)}.wl li.skip{opacity:.55}.wl span{color:var(--muted)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-block-size:44px;padding:0 18px;border-radius:999px;border:1.5px solid transparent;background:var(--brand);color:#0B1418;font-weight:700;font-size:15px;cursor:pointer;text-decoration:none;font-family:inherit}
.btn.warm{background:var(--accent);color:var(--on-accent)}.btn.ghost{background:transparent;color:var(--ink);border-color:rgba(46,196,201,.55)}
.btn.no{background:transparent;color:var(--ink);border-color:rgba(255,255,255,.25)}.btn:disabled{opacity:.5;cursor:default}
.hist{list-style:none;display:grid;gap:6px;font-size:14px}.hist li{display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;padding-block:6px;border-block-end:1px solid var(--line)}
.hist li:last-child{border:0}.hist time{color:var(--muted);font-size:13px;min-inline-size:70px}
#offline{padding:14px 18px;margin-block:16px}
.pv{border:0;padding:0;background:transparent;max-inline-size:min(560px,96vw);inline-size:100%;margin:auto;color:var(--ink)}
.pv::backdrop{background:rgba(5,10,12,.78);backdrop-filter:blur(4px)}
.pv-in{background:#111E23;border:1px solid var(--edge);border-radius:20px;max-block-size:92vh;overflow:auto}
.pv header{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:14px 16px;background:#111E23;border-block-end:1px solid var(--line)}
.pv header h2{font-size:17px;margin:0}.pv .x{margin-inline-start:auto;inline-size:40px;block-size:40px;border-radius:50%;border:1px solid var(--edge);background:transparent;color:var(--ink);font-size:22px;cursor:pointer}
.pv-tabs{display:flex;gap:4px;background:rgba(255,255,255,.06);border-radius:999px;padding:3px}
.pv-tabs button{border:0;background:transparent;color:var(--soft);padding:6px 14px;border-radius:999px;font:inherit;font-size:14px;cursor:pointer}
.pv-tabs button[aria-selected=true]{background:var(--brand);color:#0B1418;font-weight:700}
#pv-body{padding:16px;display:grid;gap:22px}
.pvp{background:#fff;color:#1c1e21;border-radius:12px;overflow:hidden}
.pvp .pw{display:flex;align-items:center;gap:10px;padding:10px 12px}.pvp .pw i{inline-size:36px;block-size:36px;border-radius:50%;background:#13ABBD;flex:none}
.pvp .pw b{display:block;font-size:14px}.pvp .pw small{color:#65676b;font-size:12px}
.pvp .cap{padding:10px 12px 12px;font-size:14.5px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}.pvp .cap a{color:#1b74e4}
.car{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;background:#000}.car img{flex:0 0 100%;inline-size:100%;aspect-ratio:4/5;object-fit:cover;scroll-snap-align:center}
.pvs{margin-inline:auto;inline-size:min(300px,80%);aspect-ratio:9/16;border-radius:14px;overflow:hidden;background:#000}.pvs img{inline-size:100%;block-size:100%;object-fit:cover}
.pvh{font-size:14px;color:var(--soft);display:flex;gap:8px;align-items:center;margin-block-end:8px}.pvh b{color:var(--ink)}
footer.wrap{padding-block:26px;font-size:13px;color:var(--muted)}
@media (max-width:700px){.head h1{font-size:24px}.card .acts .btn{flex:1}}
"""

JS = r"""<script>
(function(){
var $=function(s){return document.querySelector(s)};
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
var AG={manager:'איתן',social:'מאיה',copywriter:'נועה',creative:'יעל',video:'עומר',campaigner:'דניאל','landing-builder':'טל',analyst:'רועי',linkedin:'אורי'};
var DAYS=['ראשון','שני','שלישי','רביעי','חמישי','שישי','שבת'],HM=['ינואר','פברואר','מרץ','אפריל','מאי','יוני','יולי','אוגוסט','ספטמבר','אוקטובר','נובמבר','דצמבר'];
function when(iso){if(!iso)return '';var d=new Date(iso),s=(Date.now()-d)/1000;if(s<90)return 'עכשיו';if(s<3600)return 'לפני '+Math.round(s/60)+' דק׳';if(s<86400)return 'לפני '+Math.round(s/3600)+' שע׳';return d.getDate()+'/'+(d.getMonth()+1)}
function api(path,opts){opts=opts||{};opts.credentials='same-origin';opts.cache='no-store';return fetch(path,opts).then(function(r){return r.json().catch(function(){return {}}).then(function(d){if(!r.ok){var e=new Error(d.error||('שגיאה '+r.status));e.status=r.status;throw e}return d})})}
function post(path,body){return api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
var S={},picks={};
function load(){return api('/api/approvals').then(function(d){S=d;$('#offline').hidden=true;$('#app').hidden=false;render()}).catch(function(e){
 var o=$('#offline');o.hidden=false;o.innerHTML=(e.status===401||e.status===403)?'<b>צריך להיכנס.</b> <a href="/login?next='+encodeURIComponent(location.pathname)+'">לדף הכניסה</a>':'<b>'+esc(e.message)+'</b>'})}
function who(a){return '<span class="who">'+esc(AG[a.agent_name]||a.agent_name)+' · '+when(a.created_at)+'</span>'}
function askCard(a){var h='<article class="panel card'+(a.kind==='paid'?' paid':'')+'" data-ask="'+a.id+'" data-kind="'+a.kind+'"><h3>'+esc(a.title)+who(a)+'</h3>';
 if(a.body)h+='<div class="body">'+esc(a.body)+'</div>';
 if(a.source)h+='<p class="msg">המקור: <a href="../'+esc(a.source.replace(/^clients\/[^/]+\//,''))+'" target="_blank" rel="noopener">'+esc(a.source.split('/').pop())+'</a></p>';
 if(a.kind==='multi'){var done=((a.answer||{}).items)||{};h+='<div class="items">'+(a.items||[]).map(function(it){if(done[it.id])return '<div class="item"><b>'+esc(it.title)+'</b><p>נענה: '+esc(done[it.id].choice||done[it.id].text)+'</p></div>';
   return '<div class="item" data-item="'+esc(it.id)+'"><b>'+esc(it.title)+'</b>'+(it.text?'<p>'+esc(it.text)+'</p>':'')+((it.options||[]).length?'<div class="opts">'+it.options.map(function(o){return '<button type="button" aria-pressed="false" data-opt="'+esc(o)+'">'+esc(o)+'</button>'}).join('')+'</div>':'')+'<textarea placeholder="'+((it.options||[]).length?'הערה (לא חובה)':'התשובה שלך')+'"></textarea></div>'}).join('')+'</div>'}
 else if(a.kind!=='paid')h+='<textarea placeholder="'+(a.kind==='reply'?'התשובה שלך':'הערה (לא חובה)')+'"></textarea>';
 else h+='<textarea placeholder="הערה לאיתן (לא חובה)"></textarea><p class="msg">עולה כסף - מאשרים רק בסשן במק. מכאן אפשר להעביר לאיתן או לדחות.</p>';
 h+='<div class="acts">';
 if(a.kind==='approve')h+='<button type="button" class="btn" data-decide="approve">מאשר</button><button type="button" class="btn no" data-decide="reject">לא מאשר</button>';
 else if(a.kind==='reply')h+='<button type="button" class="btn" data-decide="reply">לשלוח</button>';
 else if(a.kind==='multi')h+='<button type="button" class="btn" data-decide="multi">לשלוח את התשובות</button>';
 else h+='<button type="button" class="btn warm" data-decide="forward">להעביר לאיתן במק</button><button type="button" class="btn no" data-decide="later">לא עכשיו</button>';
 return h+'<span class="msg" data-msg></span></div></article>'}
function wkCard(w){var ap=(S.approvals||{})[w.week]||{},busy=ap.status==='ready'||ap.status==='working';
 var items=(w.items||[]).map(function(x){return '<li'+(x.skip?' class="skip"':'')+'>'+esc(x.when)+' · '+(x.net==='facebook'?'פייסבוק':'אינסטגרם')+' · '+esc(x.kind)+' · <b>'+esc(x.name)+'</b>'+(x.skip?' <span>(כבר מתוזמן)</span>':'')+'</li>'}).join('');
 var h='<article class="panel card week"><h3>'+esc(w.title||w.week)+'<span class="who">הכינה מאיה · '+esc(w.week)+'</span></h3><ul class="wl">'+items+'</ul>';
 if(!w.ok)h+='<p class="msg err">הבדיקה במק לא עברה: '+esc((w.errors||[]).join(' · '))+'</p>';
 if(ap.status==='failed'&&ap.error)h+='<p class="msg err">'+esc(ap.error)+'</p>';
 h+='<div class="acts">'+((w.preview||[]).length?'<button type="button" class="btn ghost" data-pv="'+esc(w.week)+'">תצוגה מקדימה</button>':'');
 if(busy)h+='<span class="msg">אישרת '+when(ap.at)+'. המק מתזמן בסבב הבא (עד דקה).</span>';
 else if(ap.status==='scheduled'&&!w.pending)h+='<span class="msg">תוזמן '+when(ap.done_at)+'.</span>';
 else if(w.ok&&w.pending)h+='<button type="button" class="btn warm" data-wk="'+esc(w.week)+'" data-hash="'+esc(w.hash)+'">לתזמון ('+w.pending+' פריטים)</button><span class="msg">אורגני בלבד, בלי עלות.</span>';
 return h+'</div></article>'}
var KL={publish_landing:'פרסום דף נחיתה',create_ads:'מודעות ב-Meta, מושהות',activate_ads:'הפעלת קמפיין - עולה כסף'};
function actWarn(a){var c=a.check||{},w=(c.warnings||[]).slice();(c.lines||[]).forEach(function(l){if(/^\s*(⚠️|🟡|- )/.test(l)&&!/:\s*$/.test(l)&&w.length<8)w.push(l.replace(/^\s*(⚠️|🟡|-)\s*/,''))});return w}
function actCard(a){var c=a.check||{},st=a.status,url=(a.kind==='publish_landing'&&c.summary)?c.summary:'';
 var h='<article class="panel card act" data-act="'+a.id+'"><h3>'+esc(a.title)+' <span class="tag">'+esc(KL[a.kind]||a.kind)+'</span>'+who(a)+'</h3>';
 if(a.body)h+='<div class="body">'+esc(a.body)+'</div>';
 if(c.summary)h+='<p class="sum">'+(url?'<a href="'+esc(url)+'" target="_blank" rel="noopener" dir="ltr">'+esc(url)+'</a>':esc(c.summary))+'</p>';
 var w=actWarn(a);if(w.length)h+='<ul class="warn">'+w.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>';
 if((c.lines||[]).length)h+='<details><summary>מה המק בדק (dry-run, '+when(c.at)+')</summary><pre>'+esc(c.lines.join('\n'))+'</pre></details>';
 h+='<div class="acts">';
 if(st==='pending'||(st==='working'&&!a.approved_at))h+='<span class="msg">המק בודק (dry-run) - עד דקה.</span>';
 else if(st==='approved'||st==='working')h+='<span class="msg">אישרת '+when(a.approved_at)+'. המק מבצע עכשיו - התוצאה תופיע כאן.</span>';
 else if(st==='ready'&&S.can_act){var x=c.expect||{},act=a.kind==='activate_ads';
  h+='<button type="button" class="btn warm" data-run="'+a.id+'" data-hash="'+esc(c.hash)+'"'+(act?' data-total="'+esc(x.total_ils)+'"':'')+'>'+(act?'להפעיל, עד '+esc(x.total_ils)+' ₪':'לאשר ולבצע')+'</button><button type="button" class="btn no" data-skip="'+a.id+'">לא עכשיו</button>'+
  '<span class="msg">'+(act?'הקמפיין יתחיל להוציא כסף: '+esc(x.daily_ils)+' ₪ ליום עד '+esc(x.end)+'. עצירה - "להשהות" בדף הקמפיינים או ב-Ads Manager.':a.kind==='create_ads'?'נוצר מושהה, בלי עלות עד הפעלה ידנית.':'הדף יהיה ציבורי.')+'</span>'}
 else if(st==='ready')h+='<span class="msg">כדי לאשר צריך כניסה עם המייל שלך דרך מערכת מדפסה (לא רק עם סיסמה). <a href="'+esc(S.email_login||'/login')+'">כניסה עם Google של מערכת מדפסה</a></span>';
 return h+'<span class="msg" data-msg></span></div></article>'}
function actDone(a){var r=a.result||{},t={done:'בוצע',failed:'נכשל',refused:'המק סירב',declined:'לא עכשיו',expired:'פג',invalid:'לא עבר בדיקה'}[a.status]||a.status;
 var link=a.status==='done'&&r.url?' · <a href="'+esc(r.url)+'" target="_blank" rel="noopener" dir="ltr">'+esc(r.url.replace(/^https:\/\//,''))+'</a>':'';
 var ids=a.status==='done'&&r.created&&r.created.campaign?' · קמפיין '+esc(r.created.campaign)+' (מושהה)':'';
 return {t:a.done_at||a.updated_at,h:'<time>'+when(a.done_at||a.updated_at)+'</time><b>'+esc(a.title)+'</b><span class="who">'+esc(KL[a.kind]||a.kind)+' · '+t+link+ids+(a.error&&a.status!=='done'?' - '+esc(a.error):'')+'</span>'}}
function planCard(p){var m=p.month.split('-');return '<article class="panel card"><h3>התוכנית של '+HM[+m[1]-1]+' '+m[0]+'<span class="who">מאיה</span></h3><p class="body">עוד לא סומנה "✅ אושר". אם מאיה שלחה בקשת אישור - היא למעלה, ב"לענות". אחרת אפשר לכתוב לה מחדר הצוות.</p>'+
 '<div class="acts"><a class="btn ghost" href="../'+esc(p.file)+'" target="_blank" rel="noopener">לקרוא את התוכנית</a><a class="btn ghost" href="team.html">לחדר הצוות</a></div></article>'}
function sec(id,title,list,html,empty){return '<section class="sec" id="'+id+'"><h2>'+title+(list.length?' <span class="n">'+list.length+'</span>':'')+'</h2>'+(list.length?list.map(html).join(''):'<p class="empty">'+empty+'</p>')+'</section>'}
function render(){var asks=S.asks||[],acts=S.actions||[];var open=asks.filter(function(a){return a.status==='open'&&a.kind!=='paid'}),paid=asks.filter(function(a){return a.kind==='paid'&&(a.status==='open'||a.status==='forwarded')});
 var weeks=(S.weeks||[]).filter(function(w){var st=((S.approvals||{})[w.week]||{}).status;return w.pending||st==='ready'||st==='working'}),plans=(S.plans||[]).filter(function(p){return !p.approved});
 var n=S.count||0;$('#say').innerHTML=n?('<b>'+n+'</b> '+(n===1?'דבר מחכה':'דברים מחכים')+' לאישור שלך.'):'שום דבר לא מחכה לך כרגע.';
 var live=acts.filter(function(a){return ['pending','working','ready','approved'].indexOf(a.status)>=0});
 var h=sec('s-acts','לבצע',live,actCard,'אין פעולות שמחכות לאישור.')+sec('s-asks','לענות',open,askCard,'אין בקשות פתוחות מהצוות.')+sec('s-weeks','לתזמן',weeks,wkCard,'אין חבילות שבוע שמחכות.')+sec('s-plans','תוכניות חודשיות',plans,planCard,'כל התוכניות הקרובות אושרו.');
 h+=sec('s-paid','עולה כסף - רק בסשן במק',paid,function(a){return a.status==='forwarded'?'<article class="panel card paid"><h3>'+esc(a.title)+who(a)+'</h3><p class="msg">הועבר לאיתן '+when(a.answered_at)+' - מחכה לסשן במק.</p></article>':askCard(a)},'אין בקשות בתשלום.');
 var hist=asks.filter(function(a){return a.status==='answered'||a.status==='declined'}).map(function(a){var d=(a.answer||{}).decision;return {t:a.answered_at,h:'<time>'+when(a.answered_at)+'</time><b>'+esc(a.title)+'</b><span class="who">'+esc(AG[a.agent_name]||a.agent_name)+' · '+({approve:'אישרת',reject:'לא אישרת',later:'לא עכשיו',reply:'ענית',multi:'ענית'}[d]||(a.status==='declined'?'נדחה':'ענית'))+'</span>'}});
 Object.keys(S.approvals||{}).forEach(function(k){var ap=S.approvals[k];if(ap.status==='scheduled'||ap.status==='failed')hist.push({t:ap.done_at,h:'<time>'+when(ap.done_at)+'</time><b>'+esc(ap.title||k)+'</b><span class="who">חבילת שבוע · '+(ap.status==='scheduled'?'תוזמנה'+(ap.count?' ('+ap.count+' פריטים)':''):'לא תוזמנה')+'</span>'})});
 acts.filter(function(a){return ['pending','working','ready','approved'].indexOf(a.status)<0}).forEach(function(a){hist.push(actDone(a))});
 hist.sort(function(a,b){return (b.t||'')<(a.t||'')?-1:1});
 h+='<section class="sec"><h2>מה אישרת השבוע</h2>'+(hist.length?'<ul class="panel card hist">'+hist.slice(0,25).map(function(x){return '<li>'+x.h+'</li>'}).join('')+'</ul>':'<p class="empty">עוד אין.</p>')+'</section>';
 $('#list').innerHTML=h}
// ---- תצוגה מקדימה (העתק מצומצם מהסטודיו) ----
var pvW=null,pvNet='facebook';
function capHtml(t){return esc(t).replace(/(https?:\/\/[^\s<]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>')}
function img(src,alt){return '<img src="../'+src.split('/').map(encodeURIComponent).join('/')+'" alt="'+esc(alt||'')+'" loading="lazy">'}
function pvPost(p){var t=p.time==='now'?'מיד':((p.time||'').slice(8,10).replace(/^0/,'')+'/'+(p.time||'').slice(5,7).replace(/^0/,'')+' '+(p.time||'').slice(11,16));
 var head='<div class="pvh"><b>'+esc(p.name)+'</b><span>'+esc(t)+'</span></div>';
 if((p.platforms||[]).indexOf(pvNet)<0)return head+'<p class="msg">לא עולה ב'+(pvNet==='facebook'?'פייסבוק':'אינסטגרם')+'.</p>';
 var ims=(p.images||[]).map(function(s,i){return img(s,(p.alt||[])[i])}).join('');
 if(p.kind==='story')return head+'<div class="pvs">'+((p.images||[])[0]?img(p.images[0]):'')+'</div>';
 var cap=pvNet==='facebook'?p.caption_facebook:p.caption_instagram,car=ims?'<div class="car">'+ims+'</div>':'';
 return head+(pvNet==='facebook'?'<article class="pvp"><div class="pw"><i></i><div><b>מַּדְפֵּסָה - סדנת דפוס</b><small>'+esc(t)+'</small></div></div><div class="cap">'+capHtml(cap)+'</div>'+car+'</article>'
  :'<article class="pvp"><div class="pw"><i></i><div><b>madpesa</b></div></div>'+car+'<div class="cap"><b>madpesa</b> '+capHtml(cap)+'</div></article>')}
function renderPv(){var w=(S.weeks||[]).filter(function(x){return x.week===pvW})[0];if(!w)return;$('#pv-t').textContent=w.title||w.week;
 document.querySelectorAll('[data-pvnet]').forEach(function(b){b.setAttribute('aria-selected',String(b.dataset.pvnet===pvNet))});
 $('#pv-body').innerHTML=(w.preview||[]).map(function(p){return '<section>'+pvPost(p)+'</section>'}).join('')}
document.addEventListener('click',function(e){var t;
 if(t=e.target.closest('[data-pv]')){pvW=t.dataset.pv;pvNet='facebook';renderPv();$('#pv').showModal();return}
 if(t=e.target.closest('[data-pvnet]')){pvNet=t.dataset.pvnet;renderPv();return}
 if(e.target.closest('#pv-close')||e.target.id==='pv'){$('#pv').close();return}
 if(t=e.target.closest('.opts button')){t.parentNode.querySelectorAll('button').forEach(function(b){b.setAttribute('aria-pressed',String(b===t))});return}
 if(t=e.target.closest('[data-run]')){var a=(S.actions||[]).filter(function(x){return x.id===+t.dataset.run})[0];if(!a)return;var c=a.check||{};
  var x=c.expect||{};
  var q=a.kind==='publish_landing'?'לפרסם את הדף עכשיו?\n\nהוא יעלה לאוויר ב-'+c.summary+' ויהיה ציבורי לכולם (כדקה אחרי האישור).':
   a.kind==='activate_ads'?'להפעיל עכשיו את הקמפיין?\n\n'+c.summary+'\n\nזה מוציא כסף אמיתי: עד '+x.total_ils+' ₪ עד '+x.end+'. עצירה - "להשהות" בדף הקמפיינים או ב-Ads Manager.':
   'ליצור עכשיו ב-Meta את:\n'+c.summary+'\n\nהקמפיין, האד-סט והמודעה נוצרים מושהים. שום שקל לא יוצא עד שתפעיל ידנית ב-Ads Manager.';
  if(!confirm(q+'\n\nהמק יבצע רק את מה שבכרטיס. אם משהו ישתנה עד אז (קבצים, או התקציב ב-Meta) - הוא יעצור.'))return;
  var cm=t.closest('[data-act]').querySelector('[data-msg]');t.disabled=true;cm.textContent='שולח...';
  post('/api/actions',{id:a.id,decision:'approve',hash:t.dataset.hash}).then(function(){cm.textContent='אושר. המק מבצע בסבב הבא.';setTimeout(load,800)}).catch(function(er){cm.textContent=er.message;cm.classList.add('err');t.disabled=false});return}
 if(t=e.target.closest('[data-skip]')){var sm=t.closest('[data-act]').querySelector('[data-msg]');t.disabled=true;
  post('/api/actions',{id:+t.dataset.skip,decision:'decline'}).then(function(){setTimeout(load,300)}).catch(function(er){sm.textContent=er.message;sm.classList.add('err');t.disabled=false});return}
 if(t=e.target.closest('[data-wk]')){if(!confirm('לתזמן את חבילת השבוע? כל מה שברשימה ועוד לא מתוזמן ייכנס לתזמון בפייסבוק ובאינסטגרם.'))return;t.disabled=true;
  post('/api/studio/week',{week:t.dataset.wk,action:'ready',hash:t.dataset.hash}).then(load).catch(function(er){alert(er.message);t.disabled=false});return}
 if(t=e.target.closest('[data-decide]')){var card=t.closest('[data-ask]'),m=card.querySelector('[data-msg]'),d=t.dataset.decide,body={id:+card.dataset.ask,decision:d,note:'',answers:{}};
  if(card.dataset.kind==='multi'){card.querySelectorAll('[data-item]').forEach(function(it){var c=it.querySelector('[aria-pressed=true]'),tx=it.querySelector('textarea'),v={choice:c?c.dataset.opt:'',text:tx?tx.value.trim():''};if(v.choice||v.text)body.answers[it.dataset.item]=v});
   if(!Object.keys(body.answers).length){m.textContent='עוד לא בחרת תשובה לאף סעיף.';m.classList.add('err');return}}
  else{var ta=card.querySelector(':scope > textarea');body.note=ta?ta.value.trim():'';if(d==='reply'&&!body.note){m.textContent='כתבו קודם תשובה.';m.classList.add('err');return}}
  card.querySelectorAll('[data-decide]').forEach(function(b){b.disabled=true});m.textContent='שולח...';
  post('/api/asks',body).then(function(){m.textContent='נשלח. התשובה הולכת לסוכן.';setTimeout(load,800)}).catch(function(er){m.textContent=er.message;m.classList.add('err');card.querySelectorAll('[data-decide]').forEach(function(b){b.disabled=false})});return}
});
if(/^https?:$/.test(location.protocol)){load();setInterval(function(){if(!document.hidden&&!document.querySelector('#pv[open]')&&!document.activeElement.matches('textarea'))load()},30000)}
else{$('#offline').hidden=false;$('#offline').innerHTML='הדף הזה חי רק אונליין, אחרי כניסה.'}
})();
</script>"""


def build(client_dir, hub_dir):
    now = dt.datetime.now()
    out = hub_dir / "approvals.html"
    out.write_text(f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>מרכז האישורים - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("glow")}
{hub_theme.nav_html("approvals", None, control_page.logo_src(client_dir))}
<header class="wrap head"><h1>מרכז האישורים</h1><span class="muted" style="font-size:14px">כל מה שמחכה לך מהצוות, במקום אחד</span></header>
<main id="main" class="wrap">
<div class="panel" id="offline" hidden></div>
<div id="app" hidden>
<p class="say" id="say" aria-live="polite"></p>
<div id="list"></div>
</div>
</main>
<dialog id="pv" class="pv" aria-labelledby="pv-t"><div class="pv-in"><header><h2 id="pv-t">תצוגה מקדימה</h2>
<div class="pv-tabs" role="tablist"><button type="button" role="tab" data-pvnet="facebook" aria-selected="true">פייסבוק</button><button type="button" role="tab" data-pvnet="instagram" aria-selected="false">אינסטגרם</button></div>
<button type="button" class="x" id="pv-close" aria-label="סגירה">×</button></header><div id="pv-body"></div></div></dialog>
<footer class="wrap">דף פנימי. פרסום דפים ויצירת מודעות מושהות - מאושרים מכאן ומבוצעים במק. מה שעולה כסף - רק בסשן במק. נבנה ע"י approvals_page.py.</footer>
{JS}
</body>
</html>
""", encoding="utf-8")
    return out
