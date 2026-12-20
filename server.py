# -*- coding: utf-8 -*-
"""校园体测预约管理系统 - Web 演示版服务器（实验十）。

纯 Python 标准库实现，零依赖。运行：py server.py
架构对应实验四：表现层(HTML/JS) <-> REST 接口层(本文件) <-> 业务层(cpta.appointment_service)
"""
import json
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from cpta.appointment_service import AppointmentService
from cpta.demo import (_StubNotificationService, _StubRepository,
                       _StubScheduleService, _StubUserService)

SLOTS = {1001: ("50米跑", 2), 1002: ("1000米跑", 1), 1003: ("立定跳远", 3), 1004: ("身高体重", 3), 1005: ("肺活量", 2), 1006: ("坐位体前屈", 2)}


def build_service():
    schedule = _StubScheduleService()
    now = datetime.now()
    for sid, (name, cap) in SLOTS.items():
        schedule.add_slot(sid, capacity=cap, start=now + timedelta(hours=48))
    return AppointmentService(_StubUserService(), schedule,
                              _StubNotificationService(), _StubRepository()), schedule


SERVICE, SCHEDULE = build_service()
STU_BANNED = 9999


def result_of(r):
    return {"success": r.success, "code": r.code, "message": r.message,
            "appt_id": r.data.appt_id if r.data else None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self):
        with open("web/index.html", encoding="utf-8") as f:
            body = f.read().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            self._html()
        elif u.path == "/api/slots":
            self._json([{"id": s, "name": n, "booked": SCHEDULE.booked(s), "capacity": c}
                        for s, (n, c) in SLOTS.items()])
        elif u.path == "/api/mine":
            stu = int(parse_qs(u.query).get("stu", ["0"])[0])
            rows = [a for a in SERVICE._repository._store.values() if a.stu_id == stu]
            self._json([{"appt_id": a.appt_id, "slot_id": a.slot_id, "status": a.status}
                        for a in sorted(rows, key=lambda x: x.appt_id)])
        elif u.path == "/api/admin":
            rows = sorted(SERVICE._repository._store.values(), key=lambda x: x.appt_id)
            self._json([{"appt_id": a.appt_id, "stu_id": a.stu_id,
                         "slot_id": a.slot_id, "status": a.status} for a in rows])
        else:
            self._json({"message": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        b = self._body()
        if u.path == "/api/book":
            self._json(result_of(SERVICE.book(int(b["stu_id"]), int(b["slot_id"]))))
        elif u.path == "/api/cancel":
            self._json(result_of(SERVICE.cancel(int(b["appt_id"]))))
        elif u.path == "/api/mark":
            a = SERVICE._repository.find_by_id(int(b["appt_id"]))
            if a is None:
                self._json({"success": False, "code": "NOT_FOUND", "message": "预约记录不存在"})
            else:
                a.status = str(b["status"])
                self._json({"success": True, "code": "0", "message": "标记成功"})
        else:
            self._json({"message": "not found"}, 404)


if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000")
    print("校园体测预约管理系统 Web 演示版已启动: http://127.0.0.1:8000")
    print("按 Ctrl+C 停止")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
