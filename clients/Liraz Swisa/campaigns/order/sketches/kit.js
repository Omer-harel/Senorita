/* Sketch kit: the real cafe menu (clients/Liraz Swisa/menu.md) + a tiny cart. Sketches only - not the production kiosk. */
window.MENU = [
  { id: 'hot', name: 'שתייה חמה', img: 'img/espresso.webp', items: [
    { id: 'hafuch', name: 'הפוך', desc: 'קפה על בסיס חלב', price: 14, big: 16 },
    { id: 'americano', name: 'אמריקנו', desc: 'אספרסו ומים חמים', price: 14, big: 16 },
    { id: 'nes', name: 'נס על חלב', desc: 'קפה נס על בסיס חלב', price: 14, big: 16 },
    { id: 'choco', name: 'שוקו חם', desc: 'שוקו עשיר ומפנק', price: 14, big: 16 },
    { id: 'macchiato', name: 'מקיאטו', desc: 'אספרסו עם נגיעת חלב', price: 12 },
    { id: 'black', name: 'קפה שחור', desc: 'קלאסי', price: 10 },
    { id: 'esp-s', name: 'אספרסו קצר', desc: '', price: 10 },
    { id: 'esp-l', name: 'אספרסו ארוך', desc: '', price: 10 },
    { id: 'tea', name: 'תה', desc: 'חליטה חמה', price: 10 }
  ]},
  { id: 'cold', name: 'קרים', img: 'img/hero.webp', items: [
    { id: 'icecoffee', name: 'קפה קר', desc: '', price: 24 },
    { id: 'icecoffee-f', name: 'קפה קר בטעמים', desc: 'קרמל, וניל או קינמון', price: 29 },
    { id: 'icechoco', name: 'שוקו קר', desc: '', price: 24 },
    { id: 'iceamericano', name: 'אמריקנו קר', desc: '', price: 24 },
    { id: 'ice', name: 'אייס קפה', desc: '', price: 20 },
    { id: 'orange', name: 'תפוזים סחוטים טריים', desc: '', price: 15 }
  ]},
  { id: 'matcha', name: 'מאצ\'ה', img: 'img/f0407.jpg', items: [
    { id: 'm-caramel', name: 'מאצ\'ה קרמל', desc: '', price: 29 },
    { id: 'm-vanilla', name: 'מאצ\'ה וניל', desc: '', price: 29 },
    { id: 'm-straw', name: 'מאצ\'ה תות', desc: '', price: 29 },
    { id: 'm-mango', name: 'מאצ\'ה מנגו', desc: '', price: 29 },
    { id: 'm-coco', name: 'מאצ\'ה קוקוס', desc: '', price: 29 },
    { id: 'm-blue', name: 'מאצ\'ה אוכמניות', desc: '', price: 29 }
  ]},
  { id: 'shakes', name: 'שייקים', img: 'img/shakes.webp', items: [
    { id: 's-pink', name: 'פינק דרים', desc: 'תות, ליצ\'י, בננה', price: 34 },
    { id: 's-forest', name: 'קסם היער', desc: 'אוכמניות, דובדבן, בננה', price: 34 },
    { id: 's-tropic', name: 'טרופיקל שאנשיין', desc: 'מנגו, פסיפלורה, אננס', price: 34 },
    { id: 's-dates', name: 'פרש תמרים', desc: 'תמר, תות, בננה, קוקוס', price: 34 },
    { id: 's-purple', name: 'פרפל לאב', desc: 'אפרסק, אננס, פיטאיה', price: 34 }
  ]},
  { id: 'breakfast', name: 'ארוחת בוקר', img: 'img/p0418.jpg', items: [
    { id: 'b-israeli', name: 'ארוחת בוקר ישראלית', desc: 'מטבלים, גבינות ולחם, תפוזים סחוטים טריים, יוגורט עם גרנולה ומוזלי', price: 48 },
    { id: 'b-omelette', name: 'תוספת חביתה', desc: '', price: 10 }
  ]},
  { id: 'toasts', name: 'טוסטים', img: 'img/p0420.jpg', items: [
    { id: 't-truffle', name: 'טוסט כמהין', desc: 'גאודה, צ\'דר, מחית כמהין, זיתי קלמטה', price: 48 },
    { id: 't-yasu', name: 'טוסט יאסו', desc: 'בולגרית, צ\'דר, גאודה, פסטו אדום, עגבניות מיובשות', price: 48 },
    { id: 't-pesto', name: 'טוסט פסטו', desc: 'גאודה, צ\'דר, פסטו, זיתי קלמטה', price: 48 },
    { id: 't-kids', name: 'טוסט ילדים', desc: 'גאודה וחמאה', price: 39 }
  ]},
  { id: 'focaccia', name: 'כריכי פוקאצ\'ה', img: 'img/focaccia.webp', items: [
    { id: 'f-tuna-avo', name: 'כריך טונקדו', desc: 'פסטו, אבוקדו טרי, טונה במיונז ועגבנייה', price: 38 },
    { id: 'f-mozz', name: 'כריך מוצרלה', desc: 'מוצרלה, עגבנייה, פסטו ועלים', price: 38 },
    { id: 'f-tuna', name: 'כריך טונה קלאסי', desc: 'סלט טונה, מלפפון חמוץ, חסה וביצה קשה', price: 38 },
    { id: 'f-omelette', name: 'כריך חביתה', desc: 'גבינת שמנת, מלפפון, עגבנייה, פסטו וחסה', price: 38 },
    { id: 'f-eggs', name: 'כריך ביצים', desc: 'סלט ביצים, בצל ירוק וחסה', price: 38 }
  ]},
  { id: 'salads', name: 'סלטים', img: 'img/breakfast.webp', items: [
    { id: 'sl-caprese', name: 'קפרזה', desc: 'חסה, שרי צבעוניות, בזיליקום, מוצרלה בייבי ובלסמי', price: 52 },
    { id: 'sl-green', name: 'גרין פאוור', desc: 'חסה, גזר, שרי, קינואה, גרעיני חמנייה, חמוציות ושקדים', price: 56 },
    { id: 'sl-yasu', name: 'יאסו', desc: 'חסה, שרי צבעוניות, מלפפון, בולגרית וזיתי קלמטה', price: 52 }
  ]}
];

window.Kit = (function () {
  var cart = {}, subs = [], byId = {};
  MENU.forEach(function (c) { c.items.forEach(function (i) { i.cat = c.id; byId[i.id] = i; }); });
  function emit() { subs.forEach(function (f) { f(); }); }
  return {
    item: function (id) { return byId[id]; },
    qty: function (id) { return cart[id] || 0; },
    add: function (id) { cart[id] = (cart[id] || 0) + 1; emit(); },
    sub: function (id) { if (cart[id]) { cart[id]--; if (!cart[id]) delete cart[id]; emit(); } },
    count: function () { return Object.keys(cart).reduce(function (n, k) { return n + cart[k]; }, 0); },
    total: function () { return Object.keys(cart).reduce(function (n, k) { return n + cart[k] * byId[k].price; }, 0); },
    lines: function () { return Object.keys(cart).map(function (k) { return { item: byId[k], qty: cart[k] }; }); },
    on: function (f) { subs.push(f); },
    seed: function (ids) { ids.forEach(function (id) { cart[id] = (cart[id] || 0) + 1; }); emit(); },
    price: function (i) { return i.big ? i.price + ' / ' + i.big : String(i.price); },
    heart: '<svg viewBox="0 0 132 40" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 32 C 22 32, 34 24, 50 25 C 56 26, 61 29, 66 34 C 57 25, 49 16, 55 9 C 60 3, 66 7, 66 12 C 66 7, 72 3, 77 9 C 83 16, 75 25, 66 34 C 71 29, 76 26, 82 25 C 98 24, 110 32, 130 32"/></svg>'
  };
})();
