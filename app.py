import ipaddress
import os
from flask import Flask, jsonify, render_template_string, request
import requests
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)

# Trust 1 reverse-proxy hop (Render)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

IPINFO_TOKEN = os.getenv("IPINFO_TOKEN", "").strip()

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Terminal Visual — By Angelo Pia</title>
  <style>
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      min-height: 100%;
      background: #050505;
      color: #00ff41;
      font-family: "Courier New", Courier, monospace;
      overflow-x: hidden;
    }
    #matrixCanvas {
      position: fixed;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 0;
      opacity: 0.28;
      pointer-events: none;
    }
    .wrap {
      position: relative;
      z-index: 1;
      max-width: 820px;
      margin: 0 auto;
      padding: 24px;
    }
    .top-bar {
      display: flex;
      justify-content: space-between;
      border-bottom: 1px solid #00ff41;
      margin-bottom: 18px;
      font-size: 14px;
      background: rgba(5, 5, 5, 0.75);
      padding: 10px 12px;
    }
    .terminal {
      background: rgba(5, 12, 7, 0.86);
      border: 1px solid #00ff41;
      padding: 16px;
      min-height: 240px;
      box-shadow: 0 0 18px rgba(0, 255, 65, 0.22);
    }
    .line {
      margin: 7px 0;
      font-size: 14px;
      word-break: break-word;
    }
    .cursor {
      display: inline-block;
      width: 9px;
      height: 15px;
      background: #00ff41;
      animation: blink 0.8s infinite;
      vertical-align: middle;
    }
    @keyframes blink {
      50% { opacity: 0; }
    }
    .card {
      display: none;
      margin-top: 22px;
      border: 2px solid #00ff41;
      background: rgba(8, 20, 11, 0.9);
      padding: 18px;
      box-shadow: 0 0 20px rgba(0, 255, 65, 0.2);
    }
    .card h1 {
      margin: 0 0 8px;
      font-size: 22px;
      color: #ffffff;
    }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 10px;
      margin-top: 12px;
    }
    .meta-box {
      border: 1px solid rgba(0, 255, 65, 0.45);
      padding: 10px;
      background: rgba(9, 13, 10, 0.92);
    }
    .meta-label {
      font-size: 11px;
      opacity: 0.75;
      text-transform: uppercase;
    }
    .meta-val {
      font-size: 15px;
      color: #ffffff;
      margin-top: 4px;
    }
    .note {
      margin-top: 12px;
      font-size: 12px;
      color: #b7f7c8;
    }
  </style>
</head>
<body>
  <canvas id="matrixCanvas"></canvas>

  <div class="wrap">
    <div class="top-bar">
      <span>ANGELO_PIA://VISUAL_CONSOLE</span>
      <span>MODE: LIVE / IPINFO LITE</span>
    </div>

    <div class="terminal" id="terminal">
      <span class="cursor" id="cursor"></span>
    </div>

    <div class="card" id="resultCard">
      <h1>NETWORK SNAPSHOT — BY ANGELO PIA</h1>
      <div>Live HTTP connection & IPinfo Lite metadata:</div>
      <div class="meta-grid">
        <div class="meta-box">
          <div class="meta-label">IP Address</div>
          <div class="meta-val" id="ipVal">Loading...</div>
        </div>
        <div class="meta-box">
          <div class="meta-label">Country / Region</div>
          <div class="meta-val" id="countryVal">Loading...</div>
        </div>
        <div class="meta-box">
          <div class="meta-label">Network / ASN</div>
          <div class="meta-val" id="asnVal">Loading...</div>
        </div>
      </div>
      <div class="note" id="noteVal"></div>
    </div>
  </div>

  <script>
    const canvas = document.getElementById("matrixCanvas");
    const ctx = canvas.getContext("2d");
    const glyphs = "0123456789ABCDEF@#$%&*";
    const fontSize = 15;
    let columns = 0;
    let drops = [];

    function resizeMatrix() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
      columns = Math.floor(canvas.width / fontSize);
      drops = Array.from({ length: columns }, () => Math.random() * -50);
    }

    function drawMatrix() {
      ctx.fillStyle = "rgba(5, 5, 5, 0.08)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "#00ff41";
      ctx.font = `${fontSize}px "Courier New", monospace`;

      for (let i = 0; i < drops.length; i++) {
        const ch = glyphs[Math.floor(Math.random() * glyphs.length)];
        const x = i * fontSize;
        const y = drops[i] * fontSize;
        ctx.fillText(ch, x, y);

        if (y > canvas.height && Math.random() > 0.975) {
          drops[i] = 0;
        }
        drops[i] += 0.9;
      }
      requestAnimationFrame(drawMatrix);
    }

    window.addEventListener("resize", resizeMatrix);
    resizeMatrix();
    drawMatrix();

    const terminal = document.getElementById("terminal");
    const cursor = document.getElementById("cursor");
    const resultCard = document.getElementById("resultCard");

    function appendLine(text) {
      return new Promise((resolve) => {
        const div = document.createElement("div");
        div.className = "line";
        terminal.insertBefore(div, cursor);
        let i = 0;
        const timer = setInterval(() => {
          div.textContent += text.charAt(i);
          i++;
          if (i >= text.length) {
            clearInterval(timer);
            setTimeout(resolve, 240);
          }
        }, 18);
      });
    }

    async function runSequence() {
      await appendLine("[*] Booting visual console...");
      await appendLine("[*] Inspecting X-Forwarded-For & connection headers...");

      let info = null;
      try {
        const res = await fetch("/api/network-info");
        info = await res.json();
      } catch (err) {
        info = {
          ip: "Unavailable",
          country: "Unknown",
          country_code: "",
          asn: "N/A",
          as_name: "Fetch error",
          note: String(err)
        };
      }

      await appendLine(`[*] Resolved client IP: ${info.ip}`);
      await appendLine("[*] Querying IPinfo Lite ASN & country lookup...");
      await appendLine("[+] Sequence finished.");

      document.getElementById("ipVal").textContent = info.ip;
      document.getElementById("countryVal").textContent = info.country_code
        ? `${info.country} (${info.country_code})`
        : info.country;
      document.getElementById("asnVal").textContent = `${info.as_name} (${info.asn})`;
      document.getElementById("noteVal").textContent = info.note || "";
      resultCard.style.display = "block";
    }

    runSequence();
  </script>
</body>
</html>
"""


def extract_real_ip(req) -> tuple[str, str]:
    """
    Returns (ip_address, source_header) using the first valid global IP
    from forwarding headers so proxy/load-balancer hops are skipped.
    """
    header_candidates = [
        ("CF-Connecting-IP", req.headers.get("CF-Connecting-IP")),
        ("True-Client-IP", req.headers.get("True-Client-IP")),
        ("X-Real-IP", req.headers.get("X-Real-IP")),
        ("X-Forwarded-For", req.headers.get("X-Forwarded-For")),
    ]

    for header_name, raw_val in header_candidates:
        if not raw_val:
            continue
        for part in raw_val.split(","):
            candidate = part.strip()
            try:
                addr = ipaddress.ip_address(candidate)
                if addr.is_global:
                    return str(addr), header_name
            except ValueError:
                continue

    fallback_ip = (req.remote_addr or "127.0.0.1").strip()
    return fallback_ip, "remote_addr"


@app.route("/")
def home():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/network-info")
def network_info():
    visitor_ip, ip_source = extract_real_ip(request)
    raw_xff = (request.headers.get("X-Forwarded-For") or "").strip()

    try:
        parsed_ip = ipaddress.ip_address(visitor_ip)
        is_public = parsed_ip.is_global
    except ValueError:
        is_public = False

    if not is_public:
        return jsonify({
            "ip": visitor_ip,
            "source": ip_source,
            "x_forwarded_for": raw_xff,
            "country": "Local / Private Network",
            "country_code": "LOCAL",
            "asn": "N/A",
            "as_name": "Localhost / LAN",
            "note": f"Non-public IP ({visitor_ip}) from {ip_source}. X-Forwarded-For: '{raw_xff or 'none'}'"
        })

    if not IPINFO_TOKEN:
        return jsonify({
            "ip": visitor_ip,
            "source": ip_source,
            "x_forwarded_for": raw_xff,
            "country": "Unknown",
            "country_code": "N/A",
            "asn": "N/A",
            "as_name": "IPINFO_TOKEN not set",
            "note": "Set IPINFO_TOKEN in Render Environment Variables to fetch country & ASN."
        }), 200

    try:
        resp = requests.get(
            f"https://api.ipinfo.io/lite/{visitor_ip}",
            headers={"Authorization": f"Bearer {IPINFO_TOKEN}"},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
        return jsonify({
            "ip": data.get("ip", visitor_ip),
            "source": ip_source,
            "x_forwarded_for": raw_xff,
            "country": data.get("country", "Unknown"),
            "country_code": data.get("country_code", ""),
            "asn": data.get("asn", "N/A"),
            "as_name": data.get("as_name", "Unknown ISP/ASN"),
            "note": f"Detected via {ip_source} (X-Forwarded-For: {raw_xff or 'none'})."
        })
    except requests.RequestException as exc:
        return jsonify({
            "ip": visitor_ip,
            "source": ip_source,
            "x_forwarded_for": raw_xff,
            "country": "Unavailable",
            "country_code": "ERR",
            "asn": "N/A",
            "as_name": "Lookup failed",
            "note": f"IPinfo error: {exc}"
        }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
