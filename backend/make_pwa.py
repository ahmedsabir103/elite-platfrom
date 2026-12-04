"""تجهيز PWA: الأيقونات و manifest.json ووسوم الصفحات وتحديث sw.js. يمكن تشغيله أكثر من مرة."""
import json
import re
from pathlib import Path

from PIL import Image

FRONT = Path(__file__).resolve().parent.parent / "frontend"
ASSETS = FRONT / "assets"


def read(path):
    return path.read_bytes().decode("utf-8")


def write(path, text):
    path.write_bytes(text.encode("utf-8"))


# 1) الأيقونات
logo = Image.open(ASSETS / "elite-logo.jpg").convert("RGB")
side = max(logo.size)
square = Image.new("RGB", (side, side), logo.getpixel((0, 0)))
square.paste(logo, ((side - logo.width) // 2, (side - logo.height) // 2))
for size in (180, 192, 512):
    square.resize((size, size), Image.LANCZOS).save(ASSETS / f"icon-{size}.png")

# 2) ملف التعريف
manifest = {
    "name": "مبادرة النخبة",
    "short_name": "النخبة",
    "description": "مكتبة رقمية لطلاب الشهادة السودانية",
    "lang": "ar",
    "dir": "rtl",
    "id": "/",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": "#F7F6F2",
    "theme_color": "#F7F6F2",
    "icons": [
        {"src": f"/assets/icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": p}
        for s, p in ((192, "any"), (512, "any"), (512, "maskable"))
    ],
}
write(FRONT / "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

# 3) وسوم الصفحات
TAGS = (
    '  <link rel="manifest" href="/manifest.json">\n'
    '  <meta name="theme-color" content="#F7F6F2">\n'
    '  <link rel="apple-touch-icon" href="/assets/icon-180.png">\n'
    '  <script>if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");</script>\n'
)
count = 0
for page in FRONT.glob("*.html"):
    html = read(page)
    if 'rel="manifest"' not in html and "</head>" in html:
        write(page, html.replace("</head>", TAGS + "</head>", 1))
        count += 1

# 4) تحديث sw.js
sw = read(FRONT / "sw.js")
if "/manifest.json" not in sw:
    extra = ["/search.html", "/manifest.json", "/assets/icon-180.png",
             "/assets/icon-192.png", "/assets/icon-512.png", "/assets/welcome.css"]
    lines = "".join(f'\n  "{u}",' for u in extra if f'"{u}"' not in sw)
    sw = sw.replace("var PRECACHE = [", "var PRECACHE = [" + lines, 1)
    sw = re.sub(r'var VERSION = "v(\d+)"', lambda m: f'var VERSION = "v{int(m[1]) + 1}"', sw, count=1)
    write(FRONT / "sw.js", sw)

print(f"تم: 3 أيقونات و manifest.json، وعُدّلت {count} صفحة.")
