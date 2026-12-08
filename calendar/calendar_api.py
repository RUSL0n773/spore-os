#!/usr/bin/env python3
import os, sys, json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

sys.path.insert(0, "/opt/spore/calendar")
from calendar_backend import CalendarStore

HOST, PORT = "127.0.0.1", 47120

class CalAPIHandler(BaseHTTPRequestHandler):
    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        store = CalendarStore()
        path = urlparse(self.path).path
        if path == "/api/events":
            self._send(200, {"categories": store.get_categories(), "events": store.data["events"]})
        elif path == "/api/health":
            self._send(200, {"status": "ok", "service": "spore-calendar-api"})
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self):
        store = CalendarStore()
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)
        ev = store.add_event(
            title=data.get("title", "Без названия"),
            event_date=data["date"],
            start_time=data.get("start_time", "10:00"),
            end_time=data.get("end_time", "11:00"),
            all_day=data.get("all_day", False),
            category=data.get("category", "personal"),
            reminder_min=data.get("reminder_min", 15),
            repeat=data.get("repeat", "none"),
            notes=data.get("notes", "")
        )
        self._send(201, {"ok": True, "event": ev})

    def do_DELETE(self):
        store = CalendarStore()
        parts = urlparse(self.path).path.rstrip("/").split("/")
        ev_id = parts[-1] if parts else ""
        ok = store.delete_event(ev_id)
        self._send(200 if ok else 404, {"ok": ok})

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    HTTPServer((HOST, PORT), CalAPIHandler).serve_forever()
