/* Sketch kit (light direction, a photo per dish). Sketch only - real stills cut from Liraz's own clips; not the production kiosk. */
window.CATS = ['שתייה חמה', 'קרים', 'מאצ\'ה', 'שייקים', 'ארוחת בוקר', 'טוסטים', 'כריכי פוקאצ\'ה', 'סלטים'];
window.ITEMS = [
  { id: 'hafuch', name: 'הפוך', desc: 'קפה על בסיס חלב', price: 14, img: 'img/latte.jpg' },
  { id: 'matcha', name: 'מאצ\'ה וניל', desc: 'מאצ\'ה קרה עם וניל', price: 29, img: 'img/matcha.jpg' },
  { id: 'tuna', name: 'כריך טונה קלאסי', desc: 'סלט טונה, מלפפון חמוץ, חסה וביצה קשה', price: 38, img: 'img/tuna.jpg' },
  { id: 'breakfast', name: 'ארוחת בוקר ישראלית', desc: 'מטבלים, גבינות ולחם, תפוזים סחוטים, יוגורט עם גרנולה', price: 48, img: 'img/breakfast.jpg' },
  { id: 'shake', name: 'קסם היער', desc: 'אוכמניות, דובדבן, בננה', price: 34, img: 'img/shakes.jpg' },
  { id: 'salad', name: 'קפרזה', desc: 'חסה, שרי צבעוניות, בזיליקום, מוצרלה בייבי ובלסמי', price: 52, img: 'img/salad.jpg' },
  { id: 'tunacado', name: 'כריך טונקדו', desc: 'פסטו, אבוקדו טרי, טונה במיונז ועגבנייה', price: 38, img: 'img/tunacado.jpg' },
  { id: 'espresso', name: 'אספרסו קצר', desc: '', price: 10, img: 'img/espresso.jpg' }
];
window.Kit = (function () {
  var cart = { hafuch: 2, tuna: 1 }, subs = [], by = {};
  ITEMS.forEach(function (i) { by[i.id] = i; });
  function emit() { subs.forEach(function (f) { f(); }); }
  return {
    qty: function (id) { return cart[id] || 0; },
    add: function (id) { cart[id] = (cart[id] || 0) + 1; emit(); },
    sub: function (id) { if (cart[id]) { cart[id]--; if (!cart[id]) delete cart[id]; emit(); } },
    count: function () { return Object.keys(cart).reduce(function (n, k) { return n + cart[k]; }, 0); },
    total: function () { return Object.keys(cart).reduce(function (n, k) { return n + cart[k] * by[k].price; }, 0); },
    on: function (f) { subs.push(f); f(); }
  };
})();
