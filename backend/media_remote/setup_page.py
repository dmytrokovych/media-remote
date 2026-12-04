"""Local-only page (shown on the PC) with the QR code, address and pairing PIN."""

from __future__ import annotations

import html

import qrcode
import qrcode.image.svg


def qr_svg(data: str) -> str:
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, border=2)
    return img.to_string(encoding="unicode")


def pairing_url(ip: str, port: int, token: str) -> str:
    # The token lives in the URL fragment, which browsers never send over the network.
    return f"http://{ip}:{port}/#t={token}"


def render_setup_page(ips: list[str], port: int, token: str, pin: str, clients: int, pin_disabled: bool) -> str:
    primary = ips[0]
    others = "".join(f"<li>http://{html.escape(ip)}:{port}</li>" for ip in ips[1:])
    other_block = f"<p class='muted'>Other addresses on this PC:</p><ul>{others}</ul>" if others else ""
    pin_text = "disabled (too many wrong attempts) - use the QR code" if pin_disabled else html.escape(pin)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Media Remote - Connect your phone</title>
<style>
 body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0b0e;color:#f2f2f4;
   font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
 main{{display:flex;gap:56px;align-items:center;padding:40px;flex-wrap:wrap;justify-content:center}}
 .qr{{background:#fff;border-radius:24px;padding:20px;width:min(360px,80vw)}}
 .qr svg{{width:100%;height:auto;display:block}}
 h1{{font-size:34px;margin:0 0 8px;font-weight:650;letter-spacing:-.02em}}
 .url{{font-size:24px;font-weight:600;color:#fff;background:#1c1c22;border-radius:12px;padding:10px 16px;
   display:inline-block;margin:6px 0 18px}}
 .pin{{font-size:44px;letter-spacing:.25em;font-weight:700;font-variant-numeric:tabular-nums}}
 .muted{{color:#9a9aa6;margin:4px 0}} ol{{padding-left:20px;color:#c9c9d2}} ul{{color:#9a9aa6}}
 .dot{{display:inline-block;width:10px;height:10px;border-radius:50%;background:#3ddc84;margin-right:8px}}
</style></head>
<body><main>
 <div class="qr">{qr_svg(pairing_url(primary, port, token))}</div>
 <section>
  <h1>Connect your phone</h1>
  <ol><li>Connect the phone to the same Wi-Fi network.</li>
      <li>Scan the QR code with the camera - it pairs automatically.</li>
      <li>Or open the address below and enter the PIN.</li></ol>
  <div class="url">http://{html.escape(primary)}:{port}</div>
  <p class="muted">Pairing PIN</p><div class="pin">{pin_text}</div>
  <p class="muted"><span class="dot"></span>{clients} device(s) connected now</p>
  {other_block}
  <p class="muted">Keep the QR code private: it grants control of this PC.</p>
 </section>
</main></body></html>"""
