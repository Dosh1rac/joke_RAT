# -*- coding: utf-8 -*-
import base64
import os
import zlib

import requests

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel_template.html")
OUT_HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel.html")
OUT_URL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel_url.txt")
OUT_QR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel_qr.png")
bucket = os.environ["SC_BUCKET"].strip()
key = os.environ["SC_KEY"].strip()
version = os.environ.get("SC_VERSION", "1.0.0")

with open(TEMPLATE, "r", encoding="utf-8") as f:
    html = f.read()

html = html.replace("__BUCKET__", bucket).replace("__KEY__", key).replace("__VERSION__", version)
with open(OUT_HTML, "w", encoding="utf-8", newline="\n") as f:
    f.write(html)

payload = zlib.compress(html.encode("utf-8"), 9)
b64 = base64.b64encode(payload).decode("ascii").replace("=", "")
long_url = "https://itty.bitty.site/#/pult/" + b64

url = os.environ.get("SC_PANEL_URL", "").strip()
if not url:
    url = long_url
    try:
        r = requests.get(
            "https://tinyurl.com/api-create.php",
            params={"url": long_url}, timeout=25,
        )
        short = r.text.strip()
        if r.ok and short.startswith("https://"):
            url = short
    except requests.RequestException:
        pass

with open(OUT_URL, "w", encoding="utf-8") as f:
    f.write(url + "\n")

try:
    import qrcode
    img = qrcode.make(url)
    img.save(OUT_QR)
except Exception as e:
    print("QR пропущен:", e)

print("panel.html", len(html), "байт; ссылка", len(url), "байт")
