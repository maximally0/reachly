"""Script-free recipient pages. No requests for images, fonts, links or analytics."""

import base64
import hashlib

from fastapi.responses import HTMLResponse

STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#f7f8fa;color:#17243a;font:16px/1.6 system-ui,sans-serif;padding:clamp(20px,6vw,68px) 18px}
main{max-width:496px;margin:clamp(10px,8vh,85px) auto}
.brand{display:flex;align-items:center;gap:10px;font-weight:740;font-size:20px;letter-spacing:-.05em;margin-bottom:20px}
.brand svg{width:32px;height:32px;padding:6px;background:#0965cd;border-radius:10px;color:white}
article{padding:clamp(22px,6vw,44px);background:white;border:1px solid #dce5f1;border-radius:24px;box-shadow:0 6px 25px #152c4808}
h1{font-size:clamp(26px,6vw,34px);font-weight:650;letter-spacing:-.05em;line-height:1.14;margin:12px 0 16px;overflow-wrap:anywhere}
p{color:#475a76;margin:0}
.eyebrow{font-size:12px;font-weight:680;text-transform:uppercase;letter-spacing:.08em;color:#0756af}
button{font:inherit;font-weight:620;cursor:pointer;min-height:48px;margin-top:26px;width:100%;padding:12px 15px;background:#0865cf;color:white;border:0;border-radius:12px}
button:hover{background:#0756af}
button:focus-visible{outline:3px solid #0749ab;outline-offset:4px}
.info{font-size:14px;margin:18px 3px;line-height:1.5}
"""

HASH = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
POLICY = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
    + "form-action 'self'; img-src data:; style-src 'sha256-"
    + HASH
    + "'"
)

COPY = {
    "review": (
        "Stop future outreach",
        "Unsubscribe the address that received this email from future campaigns by this sender.",
        "You do not need an account. Closing this page without confirming leaves your preferences unchanged.",
    ),
    "done": (
        "You’re unsubscribed.",
        "This sender’s Reachly workspace will skip your address in future campaigns.",
        "You can close this page. A message already handed to a mail server may still arrive.",
    ),
    "missing": (
        "This link is unavailable",
        "We couldn’t update your preferences. Try the unsubscribe link in the most recent message from this sender.",
        "If the link still fails, reply to the original sender with “unsubscribe”.",
    ),
}


def page(step: str) -> HTMLResponse:
    # All text is constant. Never echo the bearer link, recipient or a supplied query.
    title, body, foot = COPY[step]
    form = (
        '<form method="post"><button type="submit">Unsubscribe this address</button></form>'
        if step == "review"
        else ""
    )
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<link rel="icon" href="data:,"><title>{title} · Reachly</title>
<style>{STYLE}</style></head>
<body><main>
<div class="brand"><svg viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor"
 stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
<path d="M3 9 21 3l-6 18-4-8-8-4ZM11 13 21 3"/></svg>Reachly</div>
<article><p class="eyebrow">Email preferences</p><h1>{title}</h1>
<p>{body}</p>{form}</article><p class="info">{foot}</p>
</main></body></html>""",
        status_code=404 if step == "missing" else 200,
        headers={"X-Robots-Tag": "noindex, nofollow, noarchive"},
    )
