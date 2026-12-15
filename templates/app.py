import os
from flask import Flask, jsonify, render_template, request
import requests
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)

# Trust 1 reverse-proxy hop (e.g., Render / Nginx) so request.remote_addr reflects the client IP
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

IPINFO_TOKEN = os.getenv("IPINFO_TOKEN", "").strip()


def is_public_ip(ip_str: str) -> bool:
    if not ip_str:
        return False
    private_prefixes = (
        "127.",
        "10.",
        "192.168.",
        "::1",
        "fc",
        "fd",
        "fe80:",
    )
    lowered = ip_str.lower()
    return not lowered.startswith(private_prefixes)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/network-info")
def network_info():
    visitor_ip = (request.remote_addr or "").strip()

    # Localhost/LAN visits don't have a routable public IP on IPinfo Lite
    if not is_public_ip(visitor_ip):
        return jsonify({
            "ip": visitor_ip or "127.0.0.1",
            "country": "Local / Private Network",
            "country_code": "LOCAL",
            "asn": "N/A",
            "as_name": "Localhost / LAN",
            "note": "Running locally or on a private IP; public IPinfo lookup applies on public traffic."
        })

    if not IPINFO_TOKEN:
        return jsonify({
            "ip": visitor_ip,
            "country": "Unknown",
            "country_code": "N/A",
            "asn": "N/A",
            "as_name": "IPINFO_TOKEN not set",
            "note": "Set the IPINFO_TOKEN environment variable to enable IPinfo Lite lookups."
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
            "country": data.get("country", "Unknown"),
            "country_code": data.get("country_code", ""),
            "asn": data.get("asn", "N/A"),
            "as_name": data.get("as_name", "Unknown ISP/ASN"),
            "note": "Country and ASN metadata from IPinfo Lite (simulated visual sequence)."
        })
    except requests.RequestException as exc:
        return jsonify({
            "ip": visitor_ip,
            "country": "Unavailable",
            "country_code": "ERR",
            "asn": "N/A",
            "as_name": "Lookup failed",
            "note": f"IPinfo request error: {exc}"
        }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
