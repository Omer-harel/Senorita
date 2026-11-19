# דף הלידים - clients/<לקוח>/hub/leads.html (מ-06/11/2026, בקשת מתן: דף בפני עצמו, לא טאב בחדר הצוות).
# הפניות מדפי הנחיתה (POST /api/lead) ומהזנה ידנית - לוח/רשימה, מצב, הערה וסכום עסקה. נבנה מ-build_hub.py, אונליין מאחורי הכניסה.
# הדף הוא מעטפת: הנתונים חיים מהשרת (GET /api/leads, POST /api/leads/update, POST /api/leads/add), ומהקובץ אין מה להראות.
# ה-HTML וה-JS עברו כמו שהם מטאב הלידים של team_page.py; העיצוב (כרטיסים, קנבן, צ'יפים) נשאר ב-team_page.CSS ונטען מכאן.
# הפס העליון והרקע - hub_theme.py (רק "לדף הראשי"). קישור ישן team.html#leads מפנה לכאן.

import datetime as dt

import control_page
import hub_theme
import team_art
import team_page

TZ = dt.timezone(dt.timedelta(hours=2))

LEAD_STATUS = {"new": "חדש", "replied": "נענה", "quote": "הצעה", "won": "נסגר", "lost": "לא רלוונטי"}


def view_leads():
    """הלידים (docs/leads.md): פניות מדפי הנחיתה ומהזנה ידנית. המילוי מהשכבה החיה (GET /api/leads) - מהקובץ אין מה להראות."""
    chips = '<button type="button" class="chip" data-status="open" aria-pressed="true">פתוחים</button>' + "".join(
        f'<button type="button" class="chip" data-status="{k}" aria-pressed="false">{v}</button>' for k, v in LEAD_STATUS.items()
    ) + '<button type="button" class="chip" data-status="" aria-pressed="false">הכל</button>'
    return f"""<div class="wrap ld-body">
<p class="note" data-live-off>הלידים מוצגים רק אונליין (hub.madpesa.co.il), אחרי כניסה. כאן, מהקובץ, אין מה להראות.</p>
<div class="ld-live" data-live-only hidden>
<details class="ld-add-wrap"><summary>להוסיף פנייה ידנית (הגיעה ישר לוואטסאפ או לטלפון, בלי דף נחיתה)</summary>
<form class="ld-add" id="ld-add"><label>שם<input type="text" id="ld-name" autocomplete="off"></label>
<label>טלפון<input type="tel" id="ld-phone" dir="ltr" inputmode="tel" autocomplete="off"></label>
<label>קמפיין<input type="text" id="ld-camp" list="ld-camps" dir="ltr" placeholder="למשל hitech-tshirts-a" autocomplete="off"><datalist id="ld-camps"></datalist></label>
<label>הערה<input type="text" id="ld-note"></label><button type="submit" class="btn"><svg aria-hidden="true"><use href="#i-leads"/></svg>הוספה</button></form>
<p class="hint" id="ld-add-msg" role="status"></p></details>
<div class="ld-filters"><div class="seg" id="ld-view" role="group" aria-label="תצוגה"><button type="button" data-view="board" aria-pressed="false"><svg aria-hidden="true"><use href="#i-board"/></svg>לוח</button><button type="button" data-view="list" aria-pressed="true"><svg aria-hidden="true"><use href="#i-list"/></svg>רשימה</button></div><div class="chips" id="ld-status" role="group" aria-label="סינון לפי מצב">{chips}</div>
<label class="to">קמפיין <select id="ld-campaign"><option value="">כל הקמפיינים</option></select></label></div>
<p class="ld-sum" id="ld-sum" role="status"></p>
<div class="ld-list" id="ld-list" aria-live="polite"></div>
<button type="button" class="btn ghost ld-more" id="ld-more" hidden>להציג עוד</button>
<p class="note">המצב משתנה בבורר שבכרטיס; בלוח במחשב אפשר גם לגרור כרטיס לעמודה, ובטלפון מחליקים בין העמודות. קוד הפנייה מופיע בסוף הודעת הוואטסאפ של הלקוח - ככה מתאימים שיחה לכרטיס. סכומי עסקאות נשארים כאן בלבד, מאחורי הכניסה.</p>
</div></div>"""


LEADS_JS = """<script>
(function(){
if(!/^https?:$/.test(location.protocol))return;
document.querySelectorAll('[data-live-only]').forEach(function(x){x.hidden=false;});
document.querySelectorAll('[data-live-off]').forEach(function(x){x.hidden=true;});
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function T(s){s=String(s||'');var i=s.indexOf('.');if(i>0){var j=i+1;while(j<s.length&&s[j]>='0'&&s[j]<='9')j++;s=s.slice(0,Math.min(j,i+4))+s.slice(j);}return new Date(s);}
function ago(t,now){var s=Math.max(0,(now-T(t))/1000);if(s<60)return 'עכשיו';if(s<3600)return 'לפני '+Math.round(s/60)+' דק׳';
if(s<86400)return 'לפני '+Math.round(s/3600)+' שע׳';var d=T(t);return d.getDate()+'/'+(d.getMonth()+1);}
function poll(){}   /* בחדר הצוות זה רענן את הסטטוס החי; כאן אין מה לרענן מלבד הלידים עצמם */
/* ---- לידים (docs/leads.md): נטען כשהטאב נבחר, ואז כל 15 שניות כל עוד הוא גלוי; התג מ-/api/live ---- */
var LST={new:'חדש',replied:'נענה',quote:'הצעה',won:'נסגר',lost:'לא רלוונטי'},LKD={form:'טופס',whatsapp:'וואטסאפ',phone:'טלפון',manual:'ידני'},
ldL=document.getElementById('ld-list'),ldSum=document.getElementById('ld-sum'),ldSel=document.getElementById('ld-campaign'),ldSt=document.getElementById('ld-status'),
ldP=document.getElementById('p-leads'),ldB=document.getElementById('leads-badge'),ldAdd=document.getElementById('ld-add'),ldMore=document.getElementById('ld-more'),
ldF={status:'open',campaign:''},ldSig='',ldTimer=null,ldNew=null,ldPage=1,ldLast=null,LD_PAGE=30,LD_OPEN=['new','replied','quote'],
ldViewEl=document.getElementById('ld-view'),ldColPage={},LD_COL=25,ldDrag=null,
ldView=(function(){try{var v=localStorage.getItem('ld-view');if(v==='board'||v==='list')return v;}catch(x){}return window.matchMedia&&matchMedia('(min-width:981px)').matches?'board':'list';})();   /* ברירת מחדל: לוח במחשב, רשימה בטלפון; הבחירה נשמרת */
function ldVis(){return !!ldP&&!ldP.hidden&&document.visibilityState!=='hidden';}
function leadCard(l,now){var who=l.name||('פנייה ב'+(LKD[l.kind]||l.kind)),src=[l.slug!=='manual'?l.slug:'',l.campaign,l.utm_content].filter(Boolean);
var h='<article class="lead st-'+e(l.status)+'" data-lead="'+l.id+'" data-status="'+e(l.status)+'" draggable="true"><div class="hd"><b>'+e(who)+'</b><time datetime="'+e(l.created_at)+'">'+ago(l.created_at,now)+'</time></div>';
h+='<p class="meta"><code dir="ltr">'+e(l.code)+'</code><span>'+e(LKD[l.kind]||l.kind)+'</span>'+src.map(function(x){return '<span dir="ltr">'+e(x)+'</span>';}).join('')+'</p>';
var c=[];if(l.phone)c.push('<a href="tel:'+e(l.phone)+'" dir="ltr">'+e(l.phone)+'</a>');if(l.email)c.push('<a href="mailto:'+e(l.email)+'" dir="ltr">'+e(l.email)+'</a>');
if(c.length)h+='<p class="ct">'+c.join(' · ')+'</p>';if(l.message)h+='<p class="ms">'+e(l.message)+'</p>';
var money=l.status==='quote'||l.status==='won',has=l.note||l.deal_value_ils!=null,nt=[];
if(l.note)nt.push(e(l.note));if(l.deal_value_ils!=null)nt.push('<b>'+e(Number(l.deal_value_ils).toLocaleString('he-IL'))+' ₪</b>');
if(nt.length)h+='<p class="nt">'+nt.join(' · ')+'</p>';
h+='<div class="ft"><select class="stsel" data-move aria-label="מצב הפנייה">'+Object.keys(LST).map(function(k){return '<option value="'+k+'"'+(k===l.status?' selected':'')+'>'+LST[k]+'</option>';}).join('')+'</select>';
h+='<button type="button" class="linkbtn ld-edit" data-edit>'+(has||l.name||l.phone?'עריכה':'פרטים והערה')+(money?' וסכום':'')+'</button></div>';
h+='<div class="row" data-fields hidden><input type="text" data-name value="'+e(l.name||'')+'" placeholder="שם" autocomplete="off" maxlength="120"><input type="tel" data-phone value="'+e(l.phone||'')+'" placeholder="טלפון" dir="ltr" inputmode="tel" autocomplete="off" maxlength="40"><input type="text" data-note value="'+e(l.note||'')+'" placeholder="הערה"><input type="number" inputmode="decimal" min="0" step="1" data-value value="'+e(l.deal_value_ils==null?'':l.deal_value_ils)+'" placeholder="סכום העסקה (₪)"'+(money?'':' hidden')+'><button type="button" class="btn ghost" data-save>שמירה</button></div><p class="msg" data-msg hidden></p></article>';return h;}
function ldBoard(items,now){var h='';Object.keys(LST).forEach(function(k){var col=items.filter(function(l){return l.status===k;}),shown=col.slice(0,LD_COL*(ldColPage[k]||1));
h+='<section class="kb-col c-'+k+'" data-status="'+k+'" aria-label="'+LST[k]+'"><h3 class="kb-h">'+LST[k]+'<span class="n">'+col.length+'</span></h3>'+(shown.length?shown.map(function(l){return leadCard(l,now);}).join(''):'<p class="kb-empty">ריק</p>')+(shown.length<col.length?'<button type="button" class="btn ghost kb-more" data-col="'+k+'">עוד '+(col.length-shown.length)+'</button>':'')+'</section>';});
ldL.innerHTML=h;ldMore.hidden=true;}
function ldRender(items,now){var sg=items.map(function(l){return l.id+l.status+(l.updated_at||'');}).join('|')+'#'+ldView+ldF.status+ldF.campaign+ldPage+JSON.stringify(ldColPage);if(sg===ldSig)return;ldSig=sg;
if(ldView==='board'){ldBoard(items,now);return;}
var shown=items.slice(0,LD_PAGE*ldPage);
ldL.innerHTML=shown.length?shown.map(function(l){return leadCard(l,now);}).join(''):'<p class="ld-empty">אין לידים '+(ldF.status==='open'?'פתוחים':ldF.status||ldF.campaign?'בסינון הזה':'עדיין')+'.</p>';
ldMore.hidden=shown.length>=items.length;ldMore.textContent='להציג עוד ('+(items.length-shown.length)+' נוספים)';}
function ldMatch(l){var st=ldView==='board'?'':ldF.status;   /* בלוח כל העמודות - הסינון לפי מצב לא רלוונטי */
return (st===''||(st==='open'?LD_OPEN.indexOf(l.status)>=0:l.status===st))&&(!ldF.campaign||l.campaign===ldF.campaign);}
function ldSetView(v,save){ldView=v;if(save){try{localStorage.setItem('ld-view',v);}catch(x){}}if(ldViewEl)ldViewEl.querySelectorAll('button').forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.view===v));});
if(ldSt)ldSt.hidden=v==='board';if(ldL)ldL.classList.toggle('kb',v==='board');ldSig='';ldDraw();}
if(ldViewEl)ldViewEl.addEventListener('click',function(ev){var b=ev.target.closest('button[data-view]');if(b&&b.dataset.view!==ldView)ldSetView(b.dataset.view,true);});
function ldDraw(){if(!ldLast)return;var now=T(ldLast.now),all=ldLast.items||[];ldCampaigns(all);var items=all.filter(ldMatch),nw=0,won=0;
all.forEach(function(l){if(l.status==='new')nw++;if(l.status==='won')won++;});
ldSum.textContent=all.length?items.length+' מוצגים · '+nw+' חדשים · '+won+' נסגרו · '+all.length+' סה"כ ב-90 הימים האחרונים':'עוד אין לידים.';ldRender(items,now);}
function ldCampaigns(all){var seen={};all.forEach(function(l){if(l.campaign)seen[l.campaign]=1;});var ks=Object.keys(seen).sort(),sg=ks.join('|');
if(sg===ldSel.dataset.sig)return;ldSel.dataset.sig=sg;var cur=ldSel.value;
ldSel.innerHTML='<option value="">כל הקמפיינים</option>'+ks.map(function(k){return '<option value="'+e(k)+'">'+e(k)+'</option>';}).join('');ldSel.value=cur;
var dl=document.getElementById('ld-camps');if(dl)dl.innerHTML=ks.map(function(k){return '<option value="'+e(k)+'">';}).join('');}
function loadLeads(){clearTimeout(ldTimer);if(!ldVis())return;
fetch('/api/leads?since=90&limit=300',{credentials:'same-origin',cache:'no-store'}).then(function(r){
if(r.status===401){ldSum.textContent='צריך להתחבר מחדש - רעננו את הדף.';return null;}
return r.json().catch(function(){return {};}).then(function(j){return r.ok?j:{error:j.error||('שגיאה '+r.status)};});})
.then(function(d){if(!d)return;if(d.error){ldSum.textContent=d.error;return;}ldLast=d;ldDraw();})
.catch(function(){ldSum.textContent='אין חיבור לשרת - מנסה שוב.';}).then(function(){if(ldVis())ldTimer=setTimeout(loadLeads,15000);});}
function leadsTick(d){if(ldB){ldB.hidden=!d.leads_new;ldB.textContent=d.leads_new||'';}if(d.leads_new!==ldNew){ldNew=d.leads_new;loadLeads();}}
var ldTab=document.getElementById('t-leads');if(ldTab)ldTab.addEventListener('click',function(){setTimeout(loadLeads,0);});
document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')loadLeads();});
if(ldSt)ldSt.addEventListener('click',function(ev){var c=ev.target.closest('.chip');if(!c)return;ldSt.querySelectorAll('.chip').forEach(function(x){x.setAttribute('aria-pressed','false');});
c.setAttribute('aria-pressed','true');ldF.status=c.dataset.status||'';ldPage=1;ldDraw();});
if(ldSel)ldSel.addEventListener('change',function(){ldF.campaign=ldSel.value;ldPage=1;ldDraw();});
if(ldMore)ldMore.addEventListener('click',function(){ldPage++;ldDraw();});
if(ldL)ldSetView(ldView);
function ldSay(card,t,err){var m=card.querySelector('[data-msg]');m.hidden=!t;m.className='msg'+(err?' err':'');m.textContent=t;}
function saveLead(card,body){body.id=+card.dataset.lead;card.querySelectorAll('button').forEach(function(x){x.disabled=true;});ldSay(card,'שומר...');
fetch('/api/leads/update',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){if(res.ok){var it=res.j.item;if(ldLast&&ldLast.items){var k=-1;ldLast.items.forEach(function(x,i){if(x.id===it.id)k=i;});if(k>=0)ldLast.items[k]=it;else ldLast.items.unshift(it);ldSig='';ldDraw();}
else{var x=document.createElement('div');x.innerHTML=leadCard(it,new Date());card.parentNode.replaceChild(x.firstChild,card);ldSig='';}loadLeads();poll();}
else{ldFail(card,res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשמר: '+(res.j.error||('שגיאה '+res.status)));}})
.catch(function(){ldFail(card,'אין חיבור. נסו שוב.');});}
function ldFail(card,t){card.querySelectorAll('button').forEach(function(x){x.disabled=false;});ldSay(card,t,true);if(ldView==='board')setTimeout(function(){ldSig='';ldDraw();},4000);}   /* בלוח: הכרטיס חוזר לעמודה שלו */
if(ldL)ldL.addEventListener('click',function(ev){var mr=ev.target.closest('.kb-more');if(mr){ldColPage[mr.dataset.col]=(ldColPage[mr.dataset.col]||1)+1;ldDraw();return;}
var card=ev.target.closest('.lead');if(!card)return;
var ed=ev.target.closest('[data-edit]');if(ed){var f=card.querySelector('[data-fields]');f.hidden=!f.hidden;if(!f.hidden)f.querySelector('input').focus();return;}
if(ev.target.closest('[data-save]')){var v=card.querySelector('[data-value]').value.trim();saveLead(card,{name:card.querySelector('[data-name]').value,phone:card.querySelector('[data-phone]').value,note:card.querySelector('[data-note]').value,deal_value_ils:v===''?null:v});}});
if(ldL){ldL.addEventListener('change',function(ev){var s=ev.target.closest('[data-move]');if(!s||!s.value)return;var cd=s.closest('.lead');if(s.value===cd.dataset.status)return;saveLead(cd,{status:s.value});});
/* גרירה בין עמודות (עכבר במחשב) */
ldL.addEventListener('dragstart',function(ev){var c=ev.target.closest('.lead');if(!c||ldView!=='board'){ev.preventDefault();return;}ldDrag=c;c.classList.add('dragging');try{ev.dataTransfer.setData('text/plain',c.dataset.lead);ev.dataTransfer.effectAllowed='move';}catch(x){}});
ldL.addEventListener('dragend',function(){if(ldDrag)ldDrag.classList.remove('dragging');ldDrag=null;ldL.querySelectorAll('.kb-col.over').forEach(function(c){c.classList.remove('over');});});
ldL.addEventListener('dragover',function(ev){var col=ev.target.closest('.kb-col');if(!col||!ldDrag)return;ev.preventDefault();try{ev.dataTransfer.dropEffect='move';}catch(x){}
if(!col.classList.contains('over')){ldL.querySelectorAll('.kb-col.over').forEach(function(c){c.classList.remove('over');});col.classList.add('over');}});
ldL.addEventListener('dragleave',function(ev){var col=ev.target.closest('.kb-col');if(col&&!col.contains(ev.relatedTarget))col.classList.remove('over');});
ldL.addEventListener('drop',function(ev){var col=ev.target.closest('.kb-col');if(!col||!ldDrag)return;ev.preventDefault();var card=ldDrag;ldDrag=null;col.classList.remove('over');card.classList.remove('dragging');
if(card.closest('.kb-col')===col)return;col.querySelector('.kb-h').insertAdjacentElement('afterend',card);saveLead(card,{status:col.dataset.status});});}
if(ldAdd)ldAdd.addEventListener('submit',function(ev){ev.preventDefault();var b=ldAdd.querySelector('button[type=submit]'),m=document.getElementById('ld-add-msg'),g=function(i){return document.getElementById(i).value.trim();};
var body={name:g('ld-name'),phone:g('ld-phone'),campaign:g('ld-camp'),note:g('ld-note')};
if(!body.name&&!body.phone){m.textContent='צריך לפחות שם או טלפון.';m.className='hint err';return;}b.disabled=true;m.textContent='שומר...';m.className='hint';
fetch('/api/leads/add',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){b.disabled=false;if(res.ok){ldAdd.reset();m.textContent='נוסף. קוד הפנייה: '+res.j.item.code;m.className='hint ok';ldSig='';loadLeads();poll();}
else{m.textContent=res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשמר: '+(res.j.error||('שגיאה '+res.status))+'.';m.className='hint err';}})
.catch(function(){b.disabled=false;m.textContent='אין חיבור. נסו שוב.';m.className='hint err';});});
loadLeads();
})();
</script>"""


def render(client_dir):
    now = dt.datetime.now(TZ)
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>לידים - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{team_page.CSS}</style>
</head>
<body>
{team_art.sprite([])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("leads", now, control_page.logo_src(client_dir))}
<header class="wrap hq-top"><h1>לידים</h1><p class="muted">הפניות מדפי הנחיתה ומהוואטסאפ - חדש, נענה, הצעה, נסגר</p></header>
<main id="main"><section id="p-leads" aria-label="הלידים">{view_leads()}</section></main>
<footer class="wrap">דף פנימי - לא לפרסום. הנתונים חיים מהשרת אחרי כניסה; סכומי עסקאות נשארים כאן בלבד. נבנה ע"י leads_page.py.</footer>
{LEADS_JS}
</body>
</html>
"""


def build(client_dir, hub_dir):
    out = hub_dir / "leads.html"
    out.write_text(render(client_dir), encoding="utf-8")
    return out
