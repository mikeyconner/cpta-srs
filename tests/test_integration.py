"""集成测试（实验九）：聚焦模块间接口交互场景。

被测集成体 = 预约管理模块 + 用户/排期/通知模块（实验六内存实现）真实装配。
集成策略：自顶向下——验证实验四接口 IJ-01/04/05/09 的交互语义。
运行：py -m unittest tests.test_integration -v
"""
import unittest
from datetime import datetime, timedelta

from cpta.appointment_service import AppointmentService
from cpta.demo import (_StubNotificationService, _StubRepository,
                       _StubScheduleService, _StubUserService)


class ExplodingNotificationService(_StubNotificationService):
    """故障注入：模拟通知网关宕机（SRS 4.1 容错性场景）。"""

    def send_async(self, user_id, template_code, params):
        raise ConnectionError("notification gateway down")


class IntegrationTest(unittest.TestCase):
    """接口交互集成测试用例 IT01-IT05。"""

    def setUp(self):
        self.schedule = _StubScheduleService()
        self.schedule.add_slot(1001, capacity=2, start=datetime.now() + timedelta(hours=48))
        self.schedule.add_slot(1002, capacity=1, start=datetime.now() + timedelta(hours=10))
        self.notify = _StubNotificationService()
        self.repo = _StubRepository()

    def make_service(self, notify=None):
        return AppointmentService(_StubUserService(), self.schedule,
                                  notify or self.notify, self.repo)

    def test_it01_book_happy_path_all_modules_consistent(self):
        r = self.make_service().book(2024101708, 1001)
        self.assertTrue(r.success)
        self.assertEqual(self.schedule.booked(1001), 1)
        self.assertIsNotNone(self.repo.find_by_id(r.data.appt_id))
        self.assertEqual(r.data.status, "已预约")

    def test_it02_full_slot_no_side_effects(self):
        svc = self.make_service()
        svc.book(1, 1001)
        svc.book(2, 1001)
        calls_before = self.notify.calls
        r = svc.book(3, 1001)
        self.assertEqual(r.code, "FULL")
        self.assertEqual(self.schedule.booked(1001), 2)
        self.assertEqual(len(self.repo._store), 2)
        self.assertEqual(self.notify.calls, calls_before)

    def test_it03_banned_short_circuits_schedule(self):
        from cpta.services import UserService

        class BanAll(UserService):
            def check_ban(self, stu_id):
                return True

        svc = AppointmentService(BanAll(), self.schedule, self.notify, self.repo)
        r = svc.book(1, 1001)
        self.assertEqual(r.code, "BANNED")
        self.assertEqual(self.schedule.booked(1001), 0)

    def test_it04_cancel_path_modules_consistent(self):
        svc = self.make_service()
        appt = svc.book(1, 1001).data
        calls_before = self.notify.calls
        r = svc.cancel(appt.appt_id)
        self.assertTrue(r.success)
        self.assertEqual(self.schedule.booked(1001), 0)
        self.assertEqual(self.repo.find_by_id(appt.appt_id).status, "已取消")
        self.assertEqual(self.notify.calls, calls_before + 1)

    def test_it05_notification_failure_not_blocking(self):
        svc = self.make_service(notify=ExplodingNotificationService())
        r = svc.book(2024101708, 1001)
        self.assertTrue(r.success)
        self.assertEqual(r.code, "0")
        self.assertEqual(self.schedule.booked(1001), 1)


if __name__ == "__main__":
    unittest.main()
