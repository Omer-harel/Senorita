# הדמויות של הצוות ואייקוני המצב - SVG מוטבע, צבעי מדפסה בלבד בבגדים, $0.
# כל דמות היא <symbol id="av-<id סוכן>" viewBox="0 0 80 80"> - חזה וראש, מבט קדימה.
# שימוש: <svg><use href="#av-social"/></svg>. סוכן בלי דמות מקבל את av-default.

INK, SOFT, MUTED = "#181B1E", "#3B4146", "#687077"
BRAND, B700, B800 = "#13ABBD", "#007D8C", "#066573"
ORANGE, O700 = "#EA591B", "#C44000"

TORSO = "M12 80C12 61 24 53 40 53C56 53 68 61 68 80Z"
SHADE = '<path d="M40 53C56 53 68 61 68 80H48C48 68 46 58 40 53Z" fill="#000" opacity=".14"/>'


def face(skin, hair, extra=""):
    return (f'<rect x="34" y="42" width="12" height="13" rx="4" fill="{skin}"/>'
            f'<rect x="34" y="42" width="12" height="13" rx="4" fill="#000" opacity=".12"/>'
            f'<circle cx="27" cy="35" r="3" fill="{skin}"/><circle cx="53" cy="35" r="3" fill="{skin}"/>'
            f'<ellipse cx="40" cy="33" rx="13" ry="15" fill="{skin}"/>'
            f'<path d="M33 30.5q2.2-1.4 4.4 0M42.6 30.5q2.2-1.4 4.4 0" stroke="{hair}" stroke-width="1.4" fill="none" stroke-linecap="round"/>'
            f'<circle cx="35.2" cy="34.6" r="1.6" fill="{INK}"/><circle cx="44.8" cy="34.6" r="1.6" fill="{INK}"/>'
            f'<path d="M36.2 41.2q3.8 2.8 7.6 0" stroke="{INK}" stroke-width="1.4" fill="none" stroke-linecap="round"/>{extra}')


def bust(cloth, skin, hair, back="", front="", top=""):
    return f'{back}<path d="{TORSO}" fill="{cloth}"/>{SHADE}{top}{face(skin, hair)}{front}'


AVATARS = {
    # איתן - מנכ"ל: בלייזר כהה, חולצה לבנה, שיער קצר עם שביל
    "manager": bust(INK, "#E2AE86", "#2B2118",
                    top='<path d="M33 54L40 66L47 54Z" fill="#fff"/><path d="M33 54L38 70M47 54L42 70" stroke="#3B4146" stroke-width="2"/>',
                    front='<path d="M27 30C26 18 34 13.5 41 13.5C50 13.5 55 19.5 54 30C51 24 45 21 37 22.5C32.5 23.5 29 26.5 27 30Z" fill="#2B2118"/>'),
    # מאיה - סושיאל: כתום, פקעת למעלה, עגילים
    "social": bust(ORANGE, "#C98E68", "#4A2E1E",
                   front='<circle cx="40" cy="11.5" r="6.5" fill="#4A2E1E"/>'
                         '<path d="M26 33C25 19 33 15 40 15C48 15 55 20 54 33C52 25.5 47 21.5 40 21.5C33 21.5 28 25.5 26 33Z" fill="#4A2E1E"/>'
                         '<circle cx="27" cy="40" r="1.8" fill="#13ABBD"/><circle cx="53" cy="40" r="1.8" fill="#13ABBD"/>'),
    # אורי - לינקדאין: חולצה מכופתרת בטורקיז כהה עם צווארון לבן, שיער קצר מסודר, זיפים
    "linkedin": bust("#0098A8", "#D8A27C", "#262019",
                     top='<path d="M33 54L40 61L47 54" fill="#fff"/><path d="M33 54L36.5 62L40 58.5L43.5 62L47 54" stroke="#fff" stroke-width="1.6" fill="none" stroke-linejoin="round"/>'
                         '<circle cx="40" cy="66" r="1.2" fill="#E6F9FB"/><circle cx="40" cy="73" r="1.2" fill="#E6F9FB"/>',
                     front='<path d="M27 29C26.5 18 33.5 13.5 40.5 13.5C48.5 13.5 54 18.5 53 29C51 23.5 46.5 20 40 20.5C34 21 29.5 24 27 29Z" fill="#262019"/>'
                           '<path d="M29.5 38C31 45.5 35 48.5 40 48.5C45 48.5 49 45.5 50.5 38C48.5 42.5 45 44.5 40 44.5C35 44.5 31.5 42.5 29.5 38Z" fill="#262019" opacity=".35"/>'),
    # נועה - קופי: טורקיז, שיער ארוך על הכתפיים
    "copywriter": bust(BRAND, "#F0C4A2", "#1F1A17",
                       back='<path d="M25 34C24 18 33 12.5 40 12.5C48 12.5 56 18 55 34L57.5 57C52 59.5 48 58 46 54V40H34V54C32 58 28 59.5 22.5 57Z" fill="#1F1A17"/>',
                       front='<path d="M27 30C30 20 35.5 16.5 42 16.5C48 16.5 52.5 21 53.5 28.5C46 23.5 36 24 27 30Z" fill="#1F1A17"/>'),
    # יעל - קריאייטיב: טורקיז כהה, קארה עם פוני
    "creative": bust(B800, "#EBC09C", "#7A4B2A",
                     back='<path d="M25 37C24 19 33 13.5 40 13.5C48 13.5 56 19 55 37C55 43 53.5 46 51 47.5V30H29V47.5C26.5 46 25 43 25 37Z" fill="#7A4B2A"/>',
                     top='<path d="M31 55L40 61L49 55" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round"/>',
                     front='<path d="M27 29.5C28.5 20 34 16.5 40 16.5C46 16.5 51.5 20 53 29.5C47 27 33 27 27 29.5Z" fill="#7A4B2A"/>'),
    # עומר - וידאו: קפוצ'ון אפור כהה, תלתלים, אוזניות כתומות
    "video": bust(SOFT, "#8D5A3B", "#1F1A17",
                  top='<path d="M37 56V65M43 56V65" stroke="#DDE3E6" stroke-width="1.6" stroke-linecap="round"/>',
                  front='<g fill="#1F1A17"><circle cx="30" cy="23" r="6"/><circle cx="36.5" cy="18.5" r="7"/>'
                        '<circle cx="44.5" cy="18.5" r="7"/><circle cx="51" cy="23.5" r="6"/><circle cx="27.8" cy="29" r="4"/><circle cx="52.4" cy="29.5" r="4"/></g>'
                        '<path d="M24.5 34C24.5 15 55.5 15 55.5 34" stroke="#EA591B" stroke-width="3" fill="none"/>'
                        '<rect x="21.5" y="30" width="6.5" height="11" rx="3" fill="#EA591B"/><rect x="52" y="30" width="6.5" height="11" rx="3" fill="#EA591B"/>'),
    # טל - דפי נחיתה: טורקיז עמוק, שיער מסודר עם בלורית
    "landing-builder": bust(B700, "#D9A37E", "#3B2A1F",
                            top='<path d="M33 54.5Q40 59 47 54.5" stroke="#E6F9FB" stroke-width="2" fill="none"/>',
                            front='<path d="M27 30C26.5 17.5 35 12 43 13.5C50 14.5 54.5 20.5 53 30C49.5 23 44 20.5 36.5 22C32 23 29 26 27 30Z" fill="#3B2A1F"/>'
                                  '<path d="M38 14C43 10.5 50 11.5 52 16C47 14.5 42 15 38 17Z" fill="#3B2A1F"/>'),
    # דניאל - קמפיינים: כתום עמוק, זקן, כפתורי חולצה
    "campaigner": bust(O700, "#E5B48F", "#2F241C",
                       top='<path d="M40 56V80" stroke="#FFF3EB" stroke-width="1.2" opacity=".7"/><circle cx="40" cy="63" r="1.2" fill="#FFF3EB"/><circle cx="40" cy="71" r="1.2" fill="#FFF3EB"/>',
                       front='<path d="M27 28C27 17.5 34 14.5 40 14.5C47 14.5 53 17.5 53 28C50 22.5 46 20.5 40 20.5C34 20.5 30 22.5 27 28Z" fill="#2F241C"/>'
                             '<path d="M27.5 35C28.5 46.5 34.5 50.5 40 50.5C45.5 50.5 51.5 46.5 52.5 35C49.5 41.5 45.5 43.5 40 43.5C34.5 43.5 30.5 41.5 27.5 35Z" fill="#2F241C"/>'
                             '<path d="M36.5 41.2q3.5 2.2 7 0" stroke="#E5B48F" stroke-width="1.4" fill="none" stroke-linecap="round"/>'),
    # רועי - אנליסט: סוודר אפור, משקפיים, שיער מוברש לצד
    "analyst": bust(MUTED, "#F1C7A5", "#5A5048",
                    top='<path d="M33 54L37 59L40 55L43 59L47 54" stroke="#fff" stroke-width="2" fill="none" stroke-linejoin="round"/>',
                    front='<path d="M27 30C25 19.5 31 13.5 40 13.5C49 13.5 55 18.5 54 29C50 21.5 40 18.5 27 30Z" fill="#5A5048"/>'
                          '<g stroke="#181B1E" stroke-width="1.5" fill="none"><rect x="29.8" y="31" width="10" height="7.4" rx="2.6"/>'
                          '<rect x="40.2" y="31" width="10" height="7.4" rx="2.6"/></g>'),
    "default": bust(MUTED, "#E2AE86", "#3B4146",
                    front='<path d="M27 30C26 18 34 14 40 14C47 14 54 18 53 30C49 23 33 23 27 30Z" fill="#3B4146"/>'),
}

# אייקוני מצב ופעולה - קו 2px, currentColor, בסגנון Lucide
ICONS = {
    "working": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "waiting": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "done": '<path d="M20 6 9 17l-5-5"/>',
    "failed": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "idle": '<path d="M17 8h1a4 4 0 1 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/><path d="M6 2v2M10 2v2M14 2v2"/>',
    "unknown": '<path d="M10 2v2"/><path d="M14 2v2"/><path d="M16 8a1 1 0 0 1 1 1v8a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V9a1 1 0 0 1 1-1h14a4 4 0 1 1 0 8h-1"/><path d="M6 2v2"/>',   # כוס קפה
    "send": '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    "copy": '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
    "home": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-12.2 7.5L3 21l1.9-5.4A8.4 8.4 0 1 1 21 11.5z"/>',
    "inbox": '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "alert": '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
    "office": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "board": '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/><path d="M14 4h7M14 9h7M14 15h7M14 20h7"/>',
    "line": '<rect width="8" height="8" x="3" y="3" rx="2"/><path d="M7 11v4a2 2 0 0 0 2 2h4"/><rect width="8" height="8" x="13" y="13" rx="2"/>',
    "leads": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6"/><path d="M22 11h-6"/>',   # user-plus
    "list": '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3 6h.01"/><path d="M3 12h.01"/><path d="M3 18h.01"/>',
}


def sprite(agent_ids=None):
    ids = list(AVATARS) if agent_ids is None else list(agent_ids) + ["default"]
    av = "".join(f'<symbol id="av-{i}" viewBox="0 0 80 80">{AVATARS.get(i, AVATARS["default"])}</symbol>' for i in dict.fromkeys(ids))
    ic = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                 f'stroke-linecap="round" stroke-linejoin="round">{v}</symbol>' for k, v in ICONS.items())
    return f'<svg width="0" height="0" style="position:absolute" aria-hidden="true">{av}{ic}</svg>'
