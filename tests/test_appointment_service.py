"""预约管理模块单元测试（实验八）。

对应需求：FR-003~005、FR-012、FR-014；异常码 FULL/BANNED/BAD_STATE/TIME_WINDOW/NOT_FOUND。
运行：python -m unittest discover -s tests -v   （在项目根目录执行）
"""
import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
from cpta.appointment import Appointment
from cpta.appointment_service import AppointmentService, CANCEL_WINDOW_HOURS
from cpta.services import (AppointmentRepository, NotificationService,
                           ScheduleService, UserService)


class FakeUserService(UserService):
    """测试替身：指定封禁学生集合。"""

    def __init__(self, banned=()):
        self._banned = set(banned)

    def check_ban(self, stu_id: int) -> bool:
        return stu_id in self._banned


class FakeScheduleService(ScheduleService):
    """测试替身：容量可配、起始时间可配。"""

    def __init__(self):
        self._slots = {}

    def add_slot(self, slot_id, capacity, start):
        self._slots[slot_id] = [capacity, 0, start]

    def deduct_slot(self, slot_id: int) -> bool:
        capacity, booked, _ = self._slots[slot_id]
        if booked >= capacity:
            return False
        self._slots[slot_id][1] += 1
        return True

    def release_slot(self, slot_id: int) -> None:
        if self._slots[slot_id][1] > 0:
            self._slots[slot_id][1] -= 1

    def get_slot_start_time(self, slot_id: int) -> datetime:
        return self._slots[slot_id][2]

    def booked(self, slot_id) -> int:
        return self._slots[slot_id][1]


class FakeRepository(AppointmentRepository):
    """测试替身：内存存储。"""

    def __init__(self):
        self._store = {}

    def save(self, appointment: Appointment) -> None:
        self._store[appointment.appt_id] = appointment

    def update(self, appointment: Appointment) -> None:
        self._store[appointment.appt_id] = appointment

    def find_by_id(self, appt_id: int):
        return self._store.get(appt_id)


class AppointmentServiceTest(unittest.TestCase):
    """预约/取消核心流程单元测试。"""

    def setUp(self):
        self.schedule = FakeScheduleService()
        self.schedule.add_slot(1001, capacity=2, start=datetime.now() + timedelta(hours=48))
        self.schedule.add_slot(1002, capacity=1, start=datetime.now() + timedelta(hours=10))
        self.notify = Mock(spec=NotificationService)
        self.service = AppointmentService(
            FakeUserService(banned={9999}), self.schedule, self.notify, FakeRepository())

    def test_book_success(self):
        r = self.service.book(2024101708, 1001)
        self.assertTrue(r.success)
        self.assertEqual(r.data.status, "已预约")
        self.assertEqual(self.schedule.booked(1001), 1)
        self.notify.send_async.assert_called_once_with(2024101708, "APPT_SUCCESS", str(r.data.appt_id))

    def test_book_two_students_fill_capacity(self):
        self.assertTrue(self.service.book(1, 1001).success)
        self.assertTrue(self.service.book(2, 1001).success)
        self.assertEqual(self.schedule.booked(1001), 2)

    def test_book_full_returns_full(self):
        self.service.book(1, 1001)
        self.service.book(2, 1001)
        r = self.service.book(3, 1001)
        self.assertFalse(r.success)
        self.assertEqual(r.code, "FULL")
        self.assertEqual(self.schedule.booked(1001), 2)

    def test_book_banned_returns_banned(self):
        r = self.service.book(9999, 1002)
        self.assertFalse(r.success)
        self.assertEqual(r.code, "BANNED")

    def test_cancel_success_releases_slot(self):
        appt = self.service.book(1, 1001).data
        r = self.service.cancel(appt.appt_id)
        self.assertTrue(r.success)
        self.assertEqual(self.schedule.booked(1001), 0)
        appt_now = self.service._repository.find_by_id(appt.appt_id)
        self.assertEqual(appt_now.status, "已取消")
        self.notify.send_async.assert_any_call(1, "APPT_CANCEL", str(appt.appt_id))

    def test_cancel_not_found(self):
        r = self.service.cancel(404)
        self.assertEqual(r.code, "NOT_FOUND")

    def test_cancel_twice_returns_bad_state(self):
        appt = self.service.book(1, 1001).data
        self.service.cancel(appt.appt_id)
        r = self.service.cancel(appt.appt_id)
        self.assertEqual(r.code, "BAD_STATE")

    def test_cancel_within_24h_blocked(self):
        appt = self.service.book(1, 1002).data
        r = self.service.cancel(appt.appt_id)
        self.assertFalse(r.success)
        self.assertEqual(r.code, "TIME_WINDOW")

    # ---------- TDD：边界 24 小时整（冻结时间，确定性暴露 bug#1） ----------
    @patch("cpta.appointment_service.datetime")
    def test_cancel_exactly_24h_is_blocked(self, mock_dt):
        """需求：开测前24小时【以内】不可取消——正好24小时整应被拒。

        修复前：实现用 < 比较，24h 整点被放行（bug#1）；
        修复后：改为 <=，本用例通过。
        """
        fixed_now = datetime(2026, 12, 1, 12, 0, 0)
        mock_dt.now.return_value = fixed_now
        boundary = fixed_now + timedelta(hours=CANCEL_WINDOW_HOURS)
        self.schedule.add_slot(2001, capacity=5, start=boundary)
        appt = self.service.book(1, 2001).data
        r = self.service.cancel(appt.appt_id)
        self.assertEqual(r.code, "TIME_WINDOW")


if __name__ == "__main__":
    unittest.main()