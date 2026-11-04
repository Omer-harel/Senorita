/* lead.js - רישום פניות מדפי הנחיתה של מדפסה (docs/leads.md).
   נטען בכל דף נחיתה (tools/publish-landing.py מעתיק אותו מכאן ומחליף את __LEAD_ENDPOINT__).
   מה הוא עושה: שומר את מקור הקמפיין מהכתובת (utm_*, fbclid) ושולח כל פנייה - טופס, לחיצה על וואטסאפ,
   לחיצה על טלפון - לשרת ה-hub (POST /api/lead), שרושם אותה בטאב "לידים" בחדר הצוות.
   כל פנייה מקבלת קוד קצר שמוצמד להודעת הוואטסאפ - ככה מתאימים שיחה לכרטיס.
   הדף חייב לעבוד גם בלי הקובץ הזה: הוואטסאפ נפתח כרגיל, רק בלי רישום. ES5 בכוונה, בלי ספריות. */
(function () {
  var KEY = "madpesa_lead_src";
  var ALPHA = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";          /* בלי 0/O ו-1/I/L - קוד שקוראים בקול בטלפון */
  var script = document.currentScript || (function () { var s = document.getElementsByTagName("script"); return s[s.length - 1]; })();
  var ds = (script && script.dataset) || {};

  function store() { try { return window.sessionStorage; } catch (e) { return null; } }

  /* מקור הביקור: מהכתובת אם יש utm/fbclid, אחרת מה שנשמר קודם באותו ביקור (ניווט בתוך הדף מאבד את ה-query). */
  function readSrc() {
    var q = {}, parts = (location.search || "").replace(/^\?/, "").split("&"), i, kv, k, v, found = false, st = store();
    for (i = 0; i < parts.length; i++) {
      if (!parts[i]) continue;
      kv = parts[i].split("=");
      try { k = decodeURIComponent(kv[0].replace(/\+/g, " ")); v = decodeURIComponent((kv[1] || "").replace(/\+/g, " ")); } catch (e) { continue; }
      if (/^utm_(source|medium|campaign|content|term)$/.test(k) || k === "fbclid") { q[k] = v.slice(0, 300); found = true; }
    }
    if (found) {
      q.referrer = (document.referrer || "").slice(0, 500);
      if (st) { try { st.setItem(KEY, JSON.stringify(q)); } catch (e) {} }
      return q;
    }
    if (st) { try { var saved = st.getItem(KEY); if (saved) return JSON.parse(saved); } catch (e) {} }
    q.referrer = (document.referrer || "").slice(0, 500);
    return q;
  }
  var SRC = readSrc();

  function slug() {
    if (ds.slug) return ds.slug;
    var m = location.pathname.match(/^\/([a-z0-9][a-z0-9-]*)/i);
    return m ? m[1].toLowerCase() : "home";
  }

  /* הכתובת לשליחה: בבדיקה מקומית - שרת ה-hub המקומי; בפרסום - מה שהכלי הזריק. בלי כתובת - לא שולחים. */
  function endpoint() {
    var h = location.hostname;
    if (h === "127.0.0.1" || h === "localhost") return "http://127.0.0.1:8771/api/lead";
    var ep = ds.endpoint || "";
    return (!ep || ep.indexOf("__") === 0) ? "" : ep;
  }
  var EP = endpoint();

  function code() {
    var out = "", i, a = null;
    try { if (window.crypto && crypto.getRandomValues) { a = new Uint32Array(5); crypto.getRandomValues(a); } } catch (e) { a = null; }
    for (i = 0; i < 5; i++) out += ALPHA.charAt((a ? a[i] : Math.floor(Math.random() * 1e9)) % ALPHA.length);
    return out;
  }

  /* שליחה בלי לעכב את הדף: sendBeacon (text/plain - בלי preflight), ואם אין - fetch עם keepalive. כישלון שקט. */
  function send(row) {
    if (!EP) return;
    var body = JSON.stringify(row), ok = false;
    try { if (navigator.sendBeacon) ok = navigator.sendBeacon(EP, new Blob([body], { type: "text/plain" })); } catch (e) { ok = false; }
    if (ok) return;
    try {
      if (window.fetch) fetch(EP, { method: "POST", mode: "cors", credentials: "omit", keepalive: true,
                                   headers: { "Content-Type": "text/plain" }, body: body })["catch"](function () {});
    } catch (e) {}
  }

  /* madpesaLead({kind:'form'|'whatsapp'|'phone', name, phone, email, message, website}) → קוד הפנייה (מיד). */
  function lead(opts) {
    opts = opts || {};
    var c = code();
    send({ code: c, kind: opts.kind || "whatsapp", slug: slug(),
           campaign: SRC.utm_campaign || "", utm_source: SRC.utm_source || "", utm_medium: SRC.utm_medium || "",
           utm_content: SRC.utm_content || "", utm_term: SRC.utm_term || "", fbclid: SRC.fbclid || "", referrer: SRC.referrer || "",
           name: opts.name || "", phone: opts.phone || "", email: opts.email || "", message: opts.message || "",
           website: opts.website || "" });                 /* website = honeypot: בן אדם משאיר ריק */
    lead.lastCode = c;
    return c;
  }
  lead.lastCode = "";
  lead.withCode = function (text, c) { return c ? text + "\n[קוד פנייה: " + c + "]" : text; };
  window.madpesaLead = lead;

  /* לחיצה על מספר טלפון בכל מקום בדף = פנייה בטלפון. לא עוצרים את החיוג. */
  document.addEventListener("click", function (ev) {
    var t = ev.target, a = null;
    while (t && t !== document) { if (t.tagName === "A" && /^tel:/i.test(t.getAttribute("href") || "")) { a = t; break; } t = t.parentNode; }
    if (a) lead({ kind: "phone" });
  });
})();
