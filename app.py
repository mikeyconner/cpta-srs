# -*- coding: utf-8 -*-
"""校园体测预约管理系统 - 演示版 CLI（实验十综合实战交付）。

复用实验六实现的各模块（接口注入装配），本文件仅提供交互入口。
运行：py app.py
"""
from datetime import datetime, timedelta

from cpta.appointment_service import AppointmentService
from cpta.demo import (_StubNotificationService, _StubRepository,
                       _StubScheduleService, _StubUserService)

# 演示数据：时段ID -> (项目名, 名额)
SLOTS = {
    1001: ("50米跑", 2),
    1002: ("1000米跑", 1),
    1003: ("立定跳远", 3),
}


def build_service():
    schedule = _StubScheduleService()
    now = datetime.now()
    for sid, (name, cap) in SLOTS.items():
        schedule.add_slot(sid, capacity=cap, start=now + timedelta(hours=48))
    return AppointmentService(_StubUserService(), schedule,
                              _StubNotificationService(), _StubRepository()), schedule


def show_slots(schedule):
    print()
    print("--- 可预约时段 ---")
    for sid, (name, cap) in SLOTS.items():
        print(f"  时段{sid} [{name}] 名额 {schedule.booked(sid)}/{cap}")


def main():
    service, schedule = build_service()
    print("=" * 40)
    print("  校园体测预约管理系统（演示版 v1.0）")
    print("=" * 40)
    current_stu = 2024101708
    while True:
        print()
        print(f"[当前学生 {current_stu}]")
        print("1.查询时段  2.预约  3.取消预约  4.我的预约  5.管理员名单  0.退出")
        choice = input("请选择：").strip()
        if choice == "1":
            show_slots(schedule)
        elif choice == "2":
            show_slots(schedule)
            try:
                sid = int(input("输入时段ID："))
                r = service.book(current_stu, sid)
                print("  结果：", r.message)
            except ValueError:
                print("  输入无效")
        elif choice == "3":
            try:
                aid = int(input("输入预约号："))
                r = service.cancel(aid)
                print("  结果：", r.message)
            except ValueError:
                print("  输入无效")
        elif choice == "4":
            mine = [a for a in service._repository._store.values() if a.stu_id == current_stu]
            print()
            print("--- 我的预约 ---")
            for a in mine:
                print(f"  预约号{a.appt_id} 时段{a.slot_id}[{SLOTS[a.slot_id][0]}] 状态:{a.status}")
            if not mine:
                print("  （暂无记录）")
        elif choice == "5":
            print()
            print("--- 全部预约名单（管理员视图）---")
            for a in sorted(service._repository._store.values(), key=lambda x: x.appt_id):
                print(f"  预约号{a.appt_id} 学生{a.stu_id} 时段{a.slot_id} 状态:{a.status}")
        elif choice == "0":
            print("再见！")
            break


if __name__ == "__main__":
    main()
