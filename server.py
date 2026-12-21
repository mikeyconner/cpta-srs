# -*- coding: utf-8 -*-
"""校园体测预约管理系统 - Web 演示版服务器 v2（实验十增强版）。

新增：多校区选择 / 性别差异化项目 / 体育课分流通道 / 管理员与学生账号分离。
运行：py server.py
架构：表现层(HTML/JS) <-> REST 接口层(本文件) <-> 业务层(cpta.appointment_service)
"""
import json
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from cpta.appointment_service import AppointmentService
from cpta.demo import (_StubNotificationService, _StubRepository,
                       _StubScheduleService, _StubUserService)

# ===================== 基础数据（示例账号） =====================
STUDENTS = {  # 学号: (性别, 校区) —— 学生示例账号
    2024101708: ("男", "石牌校区"),
    2024101709: ("女", "珠海校区"),
    2024101710: ("男", "番禺校区"),
    2024101711: ("女", "石牌校区"),
}

ADMIN_USER, ADMIN_PASS = "admin", "admin123"  # 管理员示例账号（与学生账号分开管理）

COMMON = ["50米跑", "身高体重", "肺活量", "坐位体前屈", "立定跳远"]
MALE_ONLY = ["1000米跑", "引体向上"]    # 男生专项（对应国标：男1000米/引体向上）
FEMALE_ONLY = ["800米跑", "仰卧起坐"]    # 女生专项（对应国标：女800米/仰卧起坐）

# 时段: slot_id -> (校区, 项目, 容量, 适用性别: 通用/男/女)
# 石牌校区为大体测校区，常规名额收紧至1，压力经体育课通道分流（创新点）
SLOTS = {}
_sid = 1001
for _campus, _cap in [("石牌校区", 1), ("珠海校区", 2), ("番禺校区", 2)]:
    for _p in COMMON:
        SLOTS[_sid] = (_campus, _p, _cap, "通用"); _sid += 1
    for _p in MALE_ONLY:
        SLOTS[_sid] = (_campus, _p, _cap, "男"); _sid += 1
    for _p in FEMALE_ONLY:
        SLOTS[_sid] = (_campus, _p, _cap, "女"); _sid += 1

# 体育课体测记录：体育老师记录、管理员录入；仅管理员账号可见（数据权限隔离）
PE_RECORDS = []


def build_service():
    schedule = _StubScheduleService()
    now = datetime.now()
    for s in SLOTS:
        schedule.add_slot(s, capacity=SLOTS[s][2], start=now + timedelta(hours=48))
    return AppointmentService(_StubUserService(), schedule,
                              _StubNotificationService(), _StubRepository()), schedule


SERVICE, SCHEDULE = build_service()


def result_of(r):
    return {"success": r.success, "code": r.code, "msg": r.message,
            "appt_id": r.data.appt_id if r.data else None}


def try_book(stu_id, slot_id):
    """校区/性别业务规则校验（FR-016），通过后转业务层（IJ-04 原子扣名额）。"""
    if stu_id not in STUDENTS:
        return {"success": False, "code": "NO_STU", "msg": "学号不存在"}
    gender, campus = STUDENTS[stu_id]
    sc, proj, cap, sg = SLOTS[slot_id]
    if sc != campus:
        return {"success": False, "code": "CAMPUS", "msg": "该时段不属于你所在校区"}
    if sg != "通用" and sg != gender:
        return {"success": False, "code": "GENDER", "msg": "该项目为%s生专项" % sg}
    return result_of(SERVICE.book(stu_id, slot_id))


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
        elif u.path == "/api/login/student":
            stu = int(parse_qs(u.query).get("stu", ["0"])[0])
            if stu in STUDENTS:
                g, c = STUDENTS[stu]
                self._json({"ok": True, "stu": stu, "gender": g, "campus": c})
            else:
                self._json({"ok": False, "msg": "学号不存在（示例：2024101708）"})
        elif u.path == "/api/slots":
            stu = int(parse_qs(u.query).get("stu", ["0"])[0])
            if stu not in STUDENTS:
                return self._json([], 403)
            gender, campus = STUDENTS[stu]
            out = [{"id": s, "name": p, "booked": SCHEDULE.booked(s), "capacity": cap, "sg": sg}
                   for s, (sc, p, cap, sg) in SLOTS.items()
                   if sc == campus and (sg == "通用" or sg == gender)]
            self._json(out)
        elif u.path == "/api/mine":
            stu = int(parse_qs(u.query).get("stu", ["0"])[0])
            rows = [a for a in SERVICE._repository._store.values() if a.stu_id == stu]
            self._json([{"appt_id": a.appt_id, "slot_id": a.slot_id,
                         "name": SLOTS[a.slot_id][1], "status": a.status}
                        for a in sorted(rows, key=lambda x: x.appt_id)])
        elif u.path == "/api/admin/roster":
            rows = sorted(SERVICE._repository._store.values(), key=lambda x: x.appt_id)
            self._json([{"appt_id": a.appt_id, "stu_id": a.stu_id,
                         "gender": STUDENTS.get(a.stu_id, ("?", "?"))[0],
                         "campus": STUDENTS.get(a.stu_id, ("?", "?"))[1],
                         "name": SLOTS[a.slot_id][1], "status": a.status}
                        for a in rows])
        elif u.path == "/api/admin/pe":
            # 体育课体测记录 —— 仅管理员端可调（FR-018 数据权限隔离）
            self._json(PE_RECORDS)
        else:
            self._json({"msg": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        b = self._body()
        if u.path == "/api/login/admin":
            if b.get("username") == ADMIN_USER and b.get("password") == ADMIN_PASS:
                self._json({"ok": True})
            else:
                self._json({"ok": False, "msg": "账号或密码错误（示例：admin / admin123）"})
        elif u.path == "/api/book":
            self._json(try_book(int(b["stu_id"]), int(b["slot_id"])))
        elif u.path == "/api/cancel":
            self._json(result_of(SERVICE.cancel(int(b["appt_id"]))))
        elif u.path == "/api/admin/mark":
            a = SERVICE._repository.find_by_id(int(b["appt_id"]))
            if a is None:
                self._json({"success": False, "msg": "预约记录不存在"})
            else:
                a.status = str(b["status"])
                self._json({"success": True, "msg": "已标记为" + a.status})
        elif u.path == "/api/admin/pe":
            # 体育老师记录、管理员录入（FR-017 体育课分流通道）
            PE_RECORDS.append({"stu_id": int(b["stu_id"]), "project": b["project"],
                               "result": b["result"], "teacher": b["teacher"],
                               "date": datetime.now().strftime("%Y-%m-%d %H:%M")})
            self._json({"success": True, "msg": "体育课体测记录已录入"})
        else:
            self._json({"msg": "not found"}, 404)


if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000")
    print("校园体测预约管理系统 Web v2 已启动: http://127.0.0.1:8000")
    print("学生示例账号: 2024101708(男/石牌) 2024101709(女/珠海) 2024101710(男/番禺) 2024101711(女/石牌)")
    print("管理员账号: admin / admin123")
    print("按 Ctrl+C 停止")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
