"""Local-only page (shown on the PC) with the QR code, address and pairing PIN.

Also explains the one-time Chrome setting that opens the home screen («Домашній екран») at start-up.
"""

from __future__ import annotations

import html

import qrcode
import qrcode.image.svg


def qr_svg(data: str, border: int = 2) -> str:
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, border=border)
    return img.to_string(encoding="unicode")


def pairing_url(ip: str, port: int, token: str) -> str:
    # The token lives in the URL fragment, which browsers never send over the network.
    return f"http://{ip}:{port}/#t={token}"


def render_setup_page(
    ips: list[str],
    port: int,
    token: str,
    pin: str,
    clients: int,
    pin_disabled: bool,
    dashboard_url: str | None = None,
) -> str:
    primary = ips[0]
    others = "".join(f"<li>http://{html.escape(ip)}:{port}</li>" for ip in ips[1:])
    other_block = f"<p class='muted'>Інші адреси цього комп’ютера:</p><ul>{others}</ul>" if others else ""
    pin_text = "вимкнено (забагато невдалих спроб), скористайтеся QR-кодом" if pin_disabled else html.escape(pin)
    pin_class = "pin small" if pin_disabled else "pin"
    chrome_block = ""
    if dashboard_url:
        url = html.escape(dashboard_url)
        chrome_block = f"""
 <section class="card">
  <h2>Домашній екран у Chrome</h2>
  <p class="muted">Домашній екран відкривається автоматично після входу у Windows. Щоб він також
   відкривався, коли ви самі запускаєте Chrome, один раз налаштуйте сторінку запуску:</p>
  <ol><li>У Chrome відкрийте <b>Налаштування → Під час запуску</b>.</li>
      <li>Виберіть <b>Відкривати певну сторінку або набір сторінок</b> → <b>Додати нову сторінку</b>.</li>
      <li>Вставте цю адресу і натисніть <b>Додати</b>:</li></ol>
  <div class="url path">{url}</div>
  <p class="muted"><a href="{url}">Відкрити домашній екран</a></p>
 </section>"""
    return f"""<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Підключення телефона</title>
<style>
 body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d0d10;color:#f6f2ec;
   font:16px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,sans-serif}}
 main{{display:flex;gap:48px;align-items:center;padding:40px;flex-wrap:wrap;justify-content:center;max-width:1200px}}
 .qr{{background:#fff;border-radius:24px;padding:20px;width:min(340px,80vw)}}
 .qr svg{{width:100%;height:auto;display:block}}
 .info{{max-width:520px}}
 h1{{font-size:34px;margin:0 0 8px;font-weight:650;letter-spacing:-.01em}}
 h2{{font-size:22px;margin:0 0 6px;font-weight:650}}
 .url{{font-size:24px;font-weight:600;color:#fff;background:#1c1c22;border:1px solid rgba(255,255,255,.08);
   border-radius:12px;padding:10px 16px;display:inline-block;margin:6px 0 18px;user-select:all}}
 .url.path{{font-size:15px;word-break:break-all;margin-bottom:6px}}
 .pin{{font-size:44px;letter-spacing:.25em;font-weight:700;font-variant-numeric:tabular-nums;color:#f2a65a}}
 .pin.small{{font-size:18px;letter-spacing:0}}
 .muted{{color:#b3aca2;margin:4px 0}} ol{{padding-left:20px;color:#d9d3ca}} ul{{color:#b3aca2}}
 .dot{{display:inline-block;width:10px;height:10px;border-radius:50%;background:#3ddc84;margin-right:8px}}
 .card{{flex-basis:100%;background:#16161b;border:1px solid rgba(255,255,255,.08);border-radius:20px;padding:22px 26px}}
 a{{color:#f2a65a}}
</style></head>
<body><main>
 <div class="qr">{qr_svg(pairing_url(primary, port, token))}</div>
 <section class="info">
  <h1>Підключення телефона</h1>
  <ol><li>Підключіть телефон до тієї самої мережі Wi-Fi.</li>
      <li>Відскануйте QR-код камерою телефона: пульт підключиться автоматично.</li>
      <li>Або відкрийте адресу нижче і введіть PIN-код.</li></ol>
  <div class="url">http://{html.escape(primary)}:{port}</div>
  <p class="muted">PIN-код для підключення</p><div class="{pin_class}">{pin_text}</div>
  <p class="muted"><span class="dot"></span>Підключено пристроїв зараз: {clients}</p>
  {other_block}
  <p class="muted">Не показуйте QR-код стороннім: він дає керування цим комп’ютером.</p>
 </section>{chrome_block}
</main></body></html>"""
