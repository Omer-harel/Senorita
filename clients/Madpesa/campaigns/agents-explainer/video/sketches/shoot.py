"""צילום הסקיצות (a/b/c.html) ל-JPG ב-1920x1080 וגיליון השוואה."""
import subprocess, sys
from pathlib import Path
from selenium import webdriver
H = Path(__file__).resolve().parent
o = webdriver.ChromeOptions(); o.add_argument("--headless=new"); o.add_argument("--window-size=1920,1080")
o.add_argument("--allow-file-access-from-files")
d = webdriver.Chrome(options=o)
d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})
names = sys.argv[1:] or ["a", "b", "c"]
for n in names:
    d.get((H / f"{n}.html").as_uri()); d.implicitly_wait(1)
    d.execute_script("return document.fonts.ready")
    d.save_screenshot(str(H / f"{n}.png"))
d.quit()
subprocess.run(["ffmpeg", "-y", "-v", "error"] + sum([["-i", str(H / f"{n}.png")] for n in names], []) +
               ["-filter_complex", "".join(f"[{i}]scale=960:540,pad=980:600:10:50:white[v{i}];" for i in range(len(names)))
                + "".join(f"[v{i}]" for i in range(len(names))) + f"hstack={len(names)}", str(H / "compare.jpg")], check=True)
print("✅", H / "compare.jpg")
