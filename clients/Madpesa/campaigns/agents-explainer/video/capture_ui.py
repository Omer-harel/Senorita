"""צילומי חדר הצוות החי לסרטון "הצוות" (גרסה 2).

מצלם את hub/team.html מהשרת המקומי (preview_start hub-live-dev, פורט 8771) ב-1440x900 x2 (מסך לפטופ),
ושולח לנועה משימה אמיתית קצרה מהדף - ומצלם כל שלב עד שהתשובה חוזרת.
הצילומים נשמרים ב-hf-team/assets/ui-*.png. לא נוגע בשאלות הפתוחות של מתן (רק מצלם אותן).

    python3 clients/Madpesa/campaigns/agents-explainer/video/capture_ui.py [--no-task | --answer | --office]
"""
import base64
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select

URL = "http://localhost:8771/hub/team.html"
OUT = Path(__file__).parent / "hf-team" / "assets"
TASK = "נועה, שתי כותרות קצרות לפוסט על כובעי רקמה לצוות. רק תשובה כאן, בלי לשנות קבצים."

opts = webdriver.ChromeOptions()
opts.add_argument("--headless=new")
opts.add_argument("--window-size=1440,900")
opts.add_argument("--lang=he")
d = webdriver.Chrome(options=opts)
d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                  {"width": 1440, "height": 900, "deviceScaleFactor": 2, "mobile": False})


def shot(name, el=None, pad=0):
    """צילום של אלמנט (או של החלון) לקובץ PNG ב-x2."""
    if el is None:
        clip = d.execute_script("return {x:0,y:window.scrollY,width:1440,height:900}")
    else:
        d.execute_script("arguments[0].scrollIntoView({block:'center'})", el)
        time.sleep(0.4)
        clip = d.execute_script(
            "const r=arguments[0].getBoundingClientRect();"
            "return {x:r.left+scrollX-arguments[1],y:r.top+scrollY-arguments[1],"
            "width:r.width+2*arguments[1],height:r.height+2*arguments[1]}", el, pad)
    clip["scale"] = 1
    png = d.execute_cdp_cmd("Page.captureScreenshot",
                            {"format": "png", "clip": clip, "captureBeyondViewport": True})
    path = OUT / f"ui-{name}.png"
    path.write_bytes(base64.b64decode(png["data"]))
    print("📸", path.name, f"{int(clip['width'])}x{int(clip['height'])}")


def shot_box(name, js):
    """צילום של מלבן שמחושב ב-JS (x, y, width, height במסמך)."""
    clip = d.execute_script(js)
    clip["scale"] = 1
    png = d.execute_cdp_cmd("Page.captureScreenshot",
                            {"format": "png", "clip": clip, "captureBeyondViewport": True})
    (OUT / f"ui-{name}.png").write_bytes(base64.b64decode(png["data"]))
    print("📸", f"ui-{name}.png", f"{int(clip['width'])}x{int(clip['height'])}")


def asks(show):
    d.execute_script("const a=document.querySelector('#live-asks-wrap');if(a)a.style.display=arguments[0]?'':'none'", show)


def top():
    asks(False)
    # הכפתור הצף "מחכים לך" ושורות "עכשיו:" החיות (משימות של סשנים אחרים) - לא נכנסים לסרטון
    d.execute_script("document.querySelectorAll('#need-fab, .now').forEach(e => e.style.display = 'none')")
    d.execute_script("window.scrollTo(0,0)")
    time.sleep(0.4)


COMPOSER = ("const f=document.querySelector('#composer').getBoundingClientRect();"
            "const b=[...document.querySelectorAll('#composer button')].find(x=>x.innerText.trim()=='שליחה לביצוע')"
            ".closest('div').getBoundingClientRect();"
            "return {x:f.left+scrollX-8,y:f.top+scrollY-8,width:f.width+16,height:b.bottom-f.top+24}")
CMD = ("const c=document.querySelector('#live-cmds').firstElementChild.getBoundingClientRect();"
       "return {x:c.left+scrollX-8,y:c.top+scrollY-8,width:c.width+16,height:c.height+16}")


def css(sel):
    return d.find_element(By.CSS_SELECTOR, sel)


def tab(tid):
    css(f"#{tid}").click()
    time.sleep(1.2)


d.get(URL)
time.sleep(4)  # עדכון חי ראשון (כל 3 שניות)

if "--office" in sys.argv:  # רק המשרד האיזומטרי עם הדמויות, בלי הממשק סביבו (לשקף הפתיחה)
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                      {"width": 1440, "height": 900, "deviceScaleFactor": 4, "mobile": False})
    time.sleep(1)
    tab("t-office")
    top()
    shot("office-floor", css(".o-office"), pad=24)
    d.quit()
    sys.exit()

if "--answer" in sys.argv:  # רק התשובה האחרונה, פתוחה
    asks(False)
    d.execute_script("const c=document.querySelector('#live-cmds').firstElementChild;"
                     "c.querySelectorAll('details').forEach(x=>x.open=true)")
    time.sleep(0.6)
    shot_box("task-answer", CMD)
    d.quit()
    sys.exit()

# שלוש התצוגות
tab("t-office")
top()
shot("office")
for b in d.find_elements(By.CSS_SELECTOR, "button.tag"):
    if b.text.startswith("נועה"):
        b.click()
        break
time.sleep(1)
top()
shot("office-noa")
tab("t-board")
top()
shot("board")
tab("t-line")
top()
shot("line")
tab("t-office")

# השאלות שמחכות למתן - רק צילום (הכותרת ושלוש השאלות הראשונות), אם עדיין יש שאלות פתוחות
asks(True)
if not d.find_elements(By.CSS_SELECTOR, "#live-asks .ask"):
    print("אין כרגע שאלות פתוחות - ui-asks.png נשאר כמו שהוא")
    d.quit()
    sys.exit()
d.execute_script("window.scrollTo(0,0)")
shot_box("asks", "const a=document.querySelector('#live-asks .ask').getBoundingClientRect();"
         "return {x:a.left+scrollX-8,y:a.top+scrollY-8,width:a.width+16,height:Math.min(a.height,1000)}")
asks(False)
shot_box("composer", COMPOSER)

if "--no-task" in sys.argv:
    d.quit()
    sys.exit()

# המשימה האמיתית לנועה
box = css("#task-text")
Select(css("#task-to")).select_by_visible_text("נועה - קופירייטרית")
box.clear()
box.send_keys(TASK)
time.sleep(0.5)
shot_box("task-typed", COMPOSER)
send = [b for b in d.find_elements(By.CSS_SELECTOR, "button") if b.text.strip() == "שליחה לביצוע"][0]
send.click()
time.sleep(2)
shot_box("task-sent", CMD)

# עד שהתשובה חוזרת: צילום של נועה במשרד ושל הרשימה "משימות ששלחת"
seen = set()
for i in range(80):  # עד 4 דקות
    time.sleep(3)
    noa = [b for b in d.find_elements(By.CSS_SELECTOR, "button.tag") if b.text.startswith("נועה")][0]
    state = noa.text.split("\n")[-1]
    if state not in seen:
        seen.add(state)
        top()
        shot(f"office-noa-{len(seen)}")
        shot_box(f"task-state-{len(seen)}", CMD)
        print("   נועה:", state)
    first = d.execute_script("const c=document.querySelector('#live-cmds');"
                             "return c&&c.firstElementChild?c.firstElementChild.innerText:''")
    if "בוצע" in first and i > 2:
        time.sleep(2)
        shot_box("task-done", CMD)
        print("✅ התשובה חזרה")
        break
d.quit()
