import os
import threading
import urllib.request
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify, make_response

app = Flask(__name__)
lock = threading.Lock()

API_TOKEN = os.environ.get("CMD_TOKEN", "mi_clave_secreta")
# Ajusta tu zona horaria si hace falta (por defecto CST / Guatemala = UTC-6)
TZ_OFFSET_HOURS = int(os.environ.get("TZ_OFFSET_HOURS", "-6"))

state = {
    "id": 0,
    "type": "none",     # "none" | "gesture" | "alert"
    "country": "",
    "sent_at": "",
    "value": ""
}


def current_local_time_str() -> str:
    tz = timezone(timedelta(hours=TZ_OFFSET_HOURS))
    return datetime.now(tz).strftime("%H:%M")


def detect_country(req) -> str:
    for header in ("CF-IPCountry", "X-Country-Code", "X-Vercel-IP-Country"):
        val = req.headers.get(header, "").strip()
        if val and val.upper() != "XX":
            return val.upper()[:16]

    xff = req.headers.get("X-Forwarded-For", "")
    ip = xff.split(",")[0].strip() if xff else (req.remote_addr or "")
    if not ip or ip in ("127.0.0.1", "localhost"):
        return "Local"

    try:
        url = f"https://ipapi.co/{ip}/country_name/"
        req_obj = urllib.request.Request(url, headers={"User-Agent": "HW364A-Relay/1.0"})
        with urllib.request.urlopen(req_obj, timeout=2.5) as resp:
            name = resp.read().decode("utf-8", errors="ignore").strip()
            if name:
                return name[:16]
    except Exception:
        pass

    return "Desconocido"


@app.after_request
def add_cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.route("/api/cmd", methods=["OPTIONS"])
def options_cmd():
    return ("", 204)


@app.route("/api/cmd", methods=["POST"])
def set_cmd():
    data = request.get_json(silent=True) or {}
    token = data.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "")
    if token != API_TOKEN:
        return jsonify({"ok": False, "error": "unauthorized"}), 401

    cmd_type = str(data.get("type", "none")).strip()[:16]
    cmd_value = str(data.get("value", "")).strip()[:75]
    # Evita romper el separador '|' en el payload compacto
    cmd_value = cmd_value.replace("|", "/")

    country = detect_country(request).replace("|", "/")
    sent_at = current_local_time_str().replace("|", ":")

    with lock:
        state["id"] += 1
        state["type"] = cmd_type
        state["country"] = country
        state["sent_at"] = sent_at
        state["value"] = cmd_value
        current = dict(state)

    return jsonify({"ok": True, "cmd": current})


# Formato compacto: id|type|country|sent_at|value
@app.route("/api/cmd", methods=["GET"])
def get_cmd():
    with lock:
        line = (
            f"{state['id']}|{state['type']}|"
            f"{state['country']}|{state['sent_at']}|{state['value']}"
        )
    resp = make_response(line, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/")
def health():
    return "OK - HW364A Relay", 200

