/*
 * Madpesa landing pages - shared site tools (served from /accessibility/site-tools.js).
 * 1. Accessibility preferences menu: a user-preference comfort tool only. It toggles classes on <html>
 *    and never rewrites content, alt text or ARIA (see .claude/skills/israeli-accessibility-compliance).
 * 2. Cookie notice: informs about Meta Pixel / measurement cookies, dismissed with "הבנתי".
 * Self-hosted, no third-party code, no tracking of its own. Preferences live in localStorage only.
 * Master copy: clients/Madpesa/landing-shared/accessibility/site-tools.js - copied by hand to
 * public/accessibility/ (same as the shared accessibility statement, see docs/landing-hosting.md).
 */
(function () {
  'use strict';
  var KEY = 'madpesa_a11y_v1', COOKIE_KEY = 'madpesa_cookie_notice_v1', P = 'mad-a11y-';
  var root = document.documentElement;

  function load(k) { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }
  function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  /* ---------- preference model ---------- */
  var OPTS = [
    { id: 'text',     label: 'הגדלת טקסט',      steps: ['', '115%', '130%', '150%'] },
    { id: 'spacing',  label: 'ריווח שורות',     steps: ['', 'מורחב', 'כפול'] },
    { id: 'contrast', label: 'ניגודיות',        steps: ['', 'גבוהה', 'שחור-לבן'] },
    { id: 'links',    label: 'הדגשת קישורים' },
    { id: 'font',     label: 'גופן קריא' },
    { id: 'headings', label: 'הדגשת כותרות' },
    { id: 'cursor',   label: 'סמן גדול' },
    { id: 'motion',   label: 'עצירת אנימציות' }
  ];
  var prefs = load(KEY) || {};

  function apply() {
    OPTS.forEach(function (o) {
      var v = prefs[o.id] || 0, max = o.steps ? o.steps.length - 1 : 1;
      if (v > max) v = prefs[o.id] = 0;
      for (var i = 1; i <= max; i++) root.classList.toggle(P + o.id + '-' + i, v === i);
    });
    if (prefs.motion) {
      document.querySelectorAll('video[autoplay]').forEach(function (v) { try { v.pause(); } catch (e) {} });
    }
  }
  apply(); // as early as possible, before first paint when loaded in <head>

  /* ---------- styles (logical properties, RTL-safe) ---------- */
  var CSS = [
    /* preference layer - content below the UI only */
    'html.' + P + 'text-1 body{zoom:1.15}html.' + P + 'text-2 body{zoom:1.3}html.' + P + 'text-3 body{zoom:1.5}',
    'html.' + P + 'spacing-1 body *:not(.mad-ui *){line-height:1.8!important}html.' + P + 'spacing-2 body *:not(.mad-ui *){line-height:2.2!important;letter-spacing:.02em!important}',
    'html.' + P + 'contrast-1 body>*:not(.mad-ui){filter:contrast(1.45)}html.' + P + 'contrast-2 body>*:not(.mad-ui){filter:grayscale(1) contrast(1.3)}',
    'html.' + P + 'links-1 a:not(.mad-ui a){text-decoration:underline!important;text-underline-offset:3px;outline:2px dashed #EA591B;outline-offset:2px}',
    'html.' + P + 'font-1 body *:not(.mad-ui *):not(svg):not(svg *){font-family:Arial,"Segoe UI",system-ui,sans-serif!important}',
    'html.' + P + 'headings-1 :is(h1,h2,h3,h4):not(.mad-ui *){outline:3px solid #13ABBD;outline-offset:4px;border-radius:4px}',
    'html.' + P + 'cursor-1,html.' + P + 'cursor-1 *{cursor:url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2740%27 height=%2740%27 viewBox=%270 0 24 24%27%3E%3Cpath d=%27M4 2l16 10-7 1.5L9.5 21z%27 fill=%27%23181B1E%27 stroke=%27white%27 stroke-width=%271.5%27/%3E%3C/svg%3E") 4 2,auto!important}',
    'html.' + P + 'motion-1 *,html.' + P + 'motion-1 *::before,html.' + P + 'motion-1 *::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}',
    'html.' + P + 'motion-1 .reveal,html.' + P + 'motion-1 [class*="reveal"]{opacity:1!important;transform:none!important}',

    /* the UI itself - keeps its own size and colours whatever the preferences are */
    '.mad-ui{font-family:Heebo,Arial,system-ui,sans-serif;font-size:16px;line-height:1.4;color:#181B1E;letter-spacing:0;zoom:1}',
    '.mad-ui *,.mad-ui *::before,.mad-ui *::after{box-sizing:border-box}',
    /* body zoom compounds into the UI - undo it so the menu keeps its size */
    'html.' + P + 'text-1 .mad-ui{zoom:.8696}html.' + P + 'text-2 .mad-ui{zoom:.7692}html.' + P + 'text-3 .mad-ui{zoom:.6667}',
    '.mad-a11y-btn{position:fixed;inset-inline-end:12px;inset-block-end:calc(var(--mad-btn-b,12px));transition:inset-block-end .2s;z-index:2147483000;inline-size:48px;block-size:48px;border-radius:50%;border:2px solid #fff;background:#007D8C;color:#fff;display:grid;place-items:center;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.25);padding:0}',
    '.mad-a11y-btn svg{inline-size:28px;block-size:28px}',
    '.mad-a11y-btn:focus-visible,.mad-a11y-panel button:focus-visible,.mad-a11y-panel a:focus-visible,.mad-cookie button:focus-visible,.mad-cookie summary:focus-visible{outline:3px solid #EA591B;outline-offset:2px}',
    '.mad-a11y-panel{position:fixed;inset-inline-end:12px;inset-block-end:calc(var(--mad-btn-b,12px) + 58px);z-index:2147483001;inline-size:min(340px,calc(100vw - 24px));max-block-size:calc(100vh - var(--mad-btn-b,12px) - 80px);overflow:auto;background:#fff;border-radius:16px;box-shadow:0 12px 40px rgba(0,0,0,.28);padding:16px}',
    '.mad-a11y-panel[hidden]{display:none}',
    '.mad-a11y-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-block-end:12px}',
    '.mad-a11y-head h2{margin:0;font-size:18px;font-weight:800;color:#181B1E}',
    '.mad-a11y-x{background:none;border:0;inline-size:36px;block-size:36px;border-radius:50%;cursor:pointer;color:#181B1E;font-size:22px;line-height:1}',
    '.mad-a11y-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0;padding:0;list-style:none}',
    '.mad-a11y-grid button{inline-size:100%;min-block-size:56px;border:2px solid #C2F0F4;background:#E6F9FB;border-radius:12px;padding:8px;font:inherit;font-size:15px;font-weight:500;color:#181B1E;cursor:pointer;text-align:center}',
    '.mad-a11y-grid button[aria-pressed="true"],.mad-a11y-grid button[data-on="1"]{background:#007D8C;border-color:#007D8C;color:#fff}',
    '.mad-a11y-grid small{display:block;font-size:12px;font-weight:400;opacity:.9}',
    '.mad-a11y-foot{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-block-start:12px;font-size:14px}',
    '.mad-a11y-foot button{background:none;border:0;padding:6px 0;font:inherit;font-size:14px;font-weight:700;color:#C44000;cursor:pointer;text-decoration:underline}',
    '.mad-a11y-foot a{color:#007D8C;font-weight:700}',

    '.mad-cookie{position:fixed;inset-inline:12px;inset-block-end:calc(var(--mad-bar-h,0px) + 12px);transition:inset-block-end .2s;z-index:2147483002;max-inline-size:560px;margin-inline:auto;background:#181B1E;color:#fff;border-radius:16px;padding:14px 16px;box-shadow:0 12px 40px rgba(0,0,0,.3);display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px}',
    '.mad-cookie p{margin:0;flex:1 1 240px;font-size:14px;line-height:1.5;color:#fff}',
    '.mad-cookie details{flex-basis:100%;font-size:13px;line-height:1.5;color:#E6F9FB}',
    '.mad-cookie summary{cursor:pointer;color:#C2F0F4;font-weight:700;inline-size:fit-content}',
    '.mad-cookie details p{margin-block-start:6px;font-size:13px;color:#E6F9FB}',
    '.mad-cookie .mad-ok{background:#13ABBD;color:#181B1E;border:0;border-radius:999px;padding:10px 22px;font:inherit;font-size:15px;font-weight:800;cursor:pointer;min-block-size:44px}',
    '@media (prefers-reduced-motion:no-preference){.mad-cookie{animation:mad-up .4s ease-out both}@keyframes mad-up{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}}',
    '@media print{.mad-ui{display:none!important}}'
  ].join('\n');

  var ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="4" r="1.6" fill="currentColor"/><path d="M5 8.5l7 1.5 7-1.5M12 10v4.5M12 14.5l-3.2 6M12 14.5l3.2 6"/></svg>';

  function el(tag, attrs, html) {
    var n = document.createElement(tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (html != null) n.innerHTML = html;
    return n;
  }

  function build() {
    if (document.querySelector('.mad-a11y-btn')) return;
    document.head.appendChild(el('style', { id: 'mad-site-tools' }, CSS));

    /* ---------- accessibility menu ---------- */
    var btn = el('button', {
      type: 'button', 'class': 'mad-ui mad-a11y-btn', 'aria-label': 'תפריט נגישות',
      'aria-expanded': 'false', 'aria-controls': 'mad-a11y-panel', 'aria-keyshortcuts': 'Alt+A', title: 'נגישות (Alt+A)'
    }, ICON);
    var panel = el('div', { id: 'mad-a11y-panel', 'class': 'mad-ui mad-a11y-panel', role: 'dialog', 'aria-modal': 'false', 'aria-labelledby': 'mad-a11y-title', hidden: '' });
    var head = el('div', { 'class': 'mad-a11y-head' }, '<h2 id="mad-a11y-title">התאמות נגישות</h2>');
    var close = el('button', { type: 'button', 'class': 'mad-a11y-x', 'aria-label': 'סגירת תפריט הנגישות' }, '&times;');
    head.appendChild(close);
    var grid = el('ul', { 'class': 'mad-a11y-grid' });
    var buttons = {};

    OPTS.forEach(function (o) {
      var li = el('li', {});
      var b = el('button', { type: 'button' });
      buttons[o.id] = b;
      b.addEventListener('click', function () {
        var max = o.steps ? o.steps.length - 1 : 1;
        prefs[o.id] = ((prefs[o.id] || 0) + 1) % (max + 1);
        save(KEY, prefs); apply(); paint();
      });
      li.appendChild(b); grid.appendChild(li);
    });

    function paint() {
      OPTS.forEach(function (o) {
        var b = buttons[o.id], v = prefs[o.id] || 0;
        if (o.steps) {
          b.setAttribute('data-on', v ? '1' : '0');
          b.innerHTML = o.label + '<small>' + (v ? o.steps[v] : 'רגיל') + '</small>';
          b.setAttribute('aria-label', o.label + ': ' + (v ? o.steps[v] : 'רגיל'));
        } else {
          b.setAttribute('aria-pressed', v ? 'true' : 'false');
          b.innerHTML = o.label + '<small>' + (v ? 'פעיל' : 'כבוי') + '</small>';
        }
      });
    }

    var foot = el('div', { 'class': 'mad-a11y-foot' });
    var reset = el('button', { type: 'button' }, 'איפוס ההגדרות');
    reset.addEventListener('click', function () { prefs = {}; save(KEY, prefs); apply(); paint(); });
    foot.appendChild(reset);
    foot.appendChild(el('a', { href: '/accessibility/' }, 'הצהרת נגישות'));

    panel.appendChild(head); panel.appendChild(grid); panel.appendChild(foot);
    paint();

    function setOpen(open) {
      panel.hidden = !open;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) { var first = grid.querySelector('button'); if (first) first.focus(); } else btn.focus();
    }
    btn.addEventListener('click', function () { setOpen(panel.hidden); });
    close.addEventListener('click', function () { setOpen(false); });
    document.addEventListener('keydown', function (e) {
      if (e.altKey && e.code === 'KeyA') { e.preventDefault(); setOpen(panel.hidden); }
      else if (e.key === 'Escape' && !panel.hidden) setOpen(false);
    });
    document.addEventListener('click', function (e) {
      if (!panel.hidden && !panel.contains(e.target) && !btn.contains(e.target)) { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
    });

    document.body.appendChild(btn);
    document.body.appendChild(panel);

    /* ---------- cookie notice ---------- */
    if (!load(COOKIE_KEY)) {
      var bar = el('div', { 'class': 'mad-ui mad-cookie', role: 'region', 'aria-label': 'הודעה על שימוש בעוגיות' },
        '<p>אנחנו משתמשים בעוגיות (Cookies) כדי למדוד ביקורים בדף ולשפר את הפרסום שלנו.</p>' +
        '<details><summary>מה זה אומר?</summary>' +
        '<p>הדף משתמש בכלי המדידה של Meta (פייסבוק ואינסטגרם), שיוצר עוגיות בדפדפן כדי לדעת שהגעתם מפרסום שלנו ואם פניתם אלינו. ' +
        'אנחנו לא אוספים דרכו שם, טלפון או פרטים מזהים אחרים. ' +
        'בחלק מהדפים יש גם מפה של Google, שנטענת רק כשמגיעים אליה, ו-Google עשויה ליצור דרכה עוגיות משלה. ' +
        'אפשר למחוק או לחסום עוגיות בהגדרות הדפדפן בכל רגע.</p></details>');
      var ok = el('button', { type: 'button', 'class': 'mad-ok' }, 'הבנתי');
      ok.addEventListener('click', function () { save(COOKIE_KEY, { ok: 1, at: Date.now() }); bar.remove(); schedule(); });
      bar.insertBefore(ok, bar.querySelector('details'));
      document.body.appendChild(bar);
    }
    schedule();
  }

  /* Keep the menu button and the cookie notice above any fixed bar the page has at the bottom (WhatsApp CTA etc.) */
  var raf = 0;
  function layout() {
    raf = 0;
    var barH = 0, vh = window.innerHeight;
    document.querySelectorAll('body > *:not(.mad-ui)').forEach(function (n) {
      var cs = getComputedStyle(n);
      if (cs.position !== 'fixed' || cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return;
      var r = n.getBoundingClientRect();
      if (r.height > 0 && r.height < vh / 3 && r.bottom >= vh - 4 && r.top < vh) barH = Math.max(barH, vh - r.top);
    });
    root.style.setProperty('--mad-bar-h', barH + 'px');
    var cookie = document.querySelector('.mad-cookie');
    var btnB = barH + 12 + (cookie ? cookie.getBoundingClientRect().height + 10 : 0);
    root.style.setProperty('--mad-btn-b', btnB + 'px');
  }
  function schedule() { if (!raf) raf = requestAnimationFrame(layout); }
  ['scroll', 'resize'].forEach(function (ev) { window.addEventListener(ev, schedule, { passive: true }); });
  document.addEventListener('mad-layout', schedule);
  window.addEventListener('load', schedule);
  setTimeout(schedule, 400); setTimeout(schedule, 1200);

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build);
  else build();
})();
