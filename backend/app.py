import os
import threading
from flask import Flask, request, jsonify, make_response

app = Flask(__name__)
lock = threading.Lock()

API_TOKEN = os.environ.get("CMD_TOKEN", "mi_clave_secreta")

state = {
    "id": 0,
    "type": "none",   # "none" | "gesture" | "alert"
    "value": ""
}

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
    cmd_value = str(data.get("value", "")).strip()[:80]

    with lock:
        state["id"] += 1
        state["type"] = cmd_type
        state["value"] = cmd_value
        current = dict(state)

    return jsonify({"ok": True, "cmd": current})

# Formato compacto id|type|value para ahorrar RAM y tiempo en el ESP8266
@app.route("/api/cmd", methods=["GET"])
def get_cmd():
    with lock:
        line = f"{state['id']}|{state['type']}|{state['value']}"
    resp = make_response(line, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp

@app.route("/")
def health():
    return "OK - HW364A Relay", 200

