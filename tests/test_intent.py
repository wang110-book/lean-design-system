"""Cross-domain intent, negative controls and rendered recommendation parity."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import recommend


def decide(text, translated=None):
    return recommend.decide(text, translated or text, lambda _: "Music Streaming")


class Intent(unittest.TestCase):
    def test_incidental_catalog_terms_do_not_decide_palette(self):
        for q, terms, label in (
            ("社区小家电维修预约", "social media booking", "Social Media App"),
            ("填写电器名称，预约", "form name booking", "Survey / Form Builder"),
            ("Community repair appointment booking with website link", None, "Anonymous Community / Confession"),
            ("字体发布官网，在线试字", "text editor website", "Wiki / Encyclopedia"),
        ):
            plan = recommend.decide(q, terms or q, lambda _: [label])
            self.assertEqual(plan["seed"], recommend.WORKFLOWS[plan["route"]][0])
        q = "community hotel booking"
        plan = recommend.decide(q, q, lambda _: ["Community", "Hotel / Accommodation"])
        self.assertEqual(plan["seed"], "Hotel / Accommodation")

    def test_direction_and_explicit_preferences(self):
        for q, name in (("给居民做公益预约", "Welcoming"), ("luxury booking", "Refined"),
                        ("industrial monitoring", "Precision"), ("安心适老预约", "Assurance"),
                        ("playful landing page", "Expressive"), ("字体发布官网，纸张质感", "Editorial")):
            self.assertTrue(decide(q)["direction"].startswith(name))
        self.assertNotIn("direction", decide("booking without a playful style"))
        self.assertNotIn("suggested_ink", decide("premium booking with blue palette"))
        self.assertEqual(decide("premium booking dark")["mode"], "dark")
        self.assertEqual(decide("editorial landing page flat design")["style"], "flat-design")
        self.assertNotIn("suggested_ink", decide("editorial landing page flat design"))
        self.assertEqual(decide("editorial landing page")["style"], "flat-design")

    def test_direction_persist_and_brand_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/design.py"),
                   "system", "welcoming booking dark", "-p", "Studio"]
            def run(*args):
                p = subprocess.run(cmd + list(args), cwd=tmp, capture_output=True, timeout=60, encoding="utf8")
                self.assertEqual(p.returncode, 0, p.stderr)
                return p.stdout
            self.assertIn("**Direction:** Welcoming", run())
            run("--persist", "-o", tmp)
            master = (Path(tmp) / "design-system/studio/MASTER.md").read_text("utf8")
            self.assertEqual(master.count("**Direction:** Welcoming"), 1)
            plain = json.loads(run("--tokens", "dtcg"))["color"]
            brand = json.loads(run("--tokens", "dtcg", "--brand", "#C44821"))["color"]
            self.assertNotEqual(brand["primary"], plain["primary"])
            self.assertIn("brand", brand)
            self.assertNotIn("brand", plain)

    def test_schedule_across_domains_and_wordings(self):
        for text in (
            "music festival event schedule artist lineup stage timetable personal itinerary conflicts",
            "三天四个舞台的音乐节，查看演出时间表和艺人阵容，按曲风筛选，安排个人行程并解决时间冲突，导出日历",
            "event schedule calendar multiple stages artist lineup personal agenda overlapping performances export",
            "education app class timetable with searchable sessions",
            "医院护士排班，列出各病区的值班时间",
            "web app for overlapping resource time slots",
            "旅行行程冲突提醒和导出",
            "warehouse calendar conflicts",
            "设备开始和结束时间，标记重叠的任务",
            "compare start and end times across rooms and flag clashes",
        ):
            with self.subTest(text=text):
                plan = decide(text)
                self.assertEqual(plan["route"], "schedule")
                self.assertEqual(plan["seed"], "Calendar & Scheduling App")
                self.assertEqual(plan, decide(text))
                self.assertNotIn("interaction", plan)

    def test_stronger_intent_and_weak_evidence(self):
        cases = [
            ("appointment scheduler with a timetable", "booking"),
            ("会议室预约，按日历展示可预订时段", "booking"),
            ("book a time slot on the team schedule", "booking"),
            ("landing page for a calendar planner", "marketing"),
            ("排班工具产品官网，介绍如何解决日程冲突", "marketing"),
            ("calendar view settings", "settings"),
            ("analytics dashboard for team schedules", "dashboard"),
            ("日程管理后台，批量编辑记录", "admin"),
            ("不要预约，只做排期", "schedule"),
            ("calendar export", None),
            ("music streaming", None),
            ("schedule a notification", None),
            ("start resolving conflicts", None),
            ("开始时间和结束时间输入框", None),
            ("conflicts", None),
            ("filter", None),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(decide(text)["route"], expected)
        self.assertNotEqual(decide("不要日程表，纯播放", "timetable")["route"], "schedule")

    def test_cross_signal_record_and_action_matching(self):
        for text, route in [
            ("edit client records", "admin"),
            ("按日期搜索台账，批量归档", "admin"),
            ("search and edit playlists", "app"),
            ("按标签筛选并取消收藏", "app"),
            ("filter and save bookmarks", "app"),
            ("Build a help-desk conversation workspace for a campus library. Retry failed messages, retain drafts and attach documents.", "chat"),
            ("form error message on submit", None),
            ("filter rows without edit", None),
            ("search only, no edit or remove", None),
        ]:
            with self.subTest(text=text):
                self.assertEqual(decide(text)["route"], route)

    def test_conditional_corpus_advice_and_exclusions(self):
        plan = decide("dark shift planner, replace assignments, no animation")
        self.assertEqual(plan["mode"], "dark")
        self.assertIn("motion", plan["avoid"])
        self.assertIn("Undo", plan["interaction"])
        self.assertLessEqual(len(plan["interaction"]), 240)
        self.assertIn("Confirm", decide("管理后台，归档或永久删除记录")["interaction"])
        for text in ("编辑记录，不要归档或移除", "admin without archive or purge",
                     "website for an archive", "app settings"):
            self.assertNotIn("interaction", decide(text))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            decide("dark light class timetable")

    def test_catalog_needs_evidence_beyond_record_type(self):
        def lookup(_):
            return "Patient Portal / Health Records"

        for q in ("archiving supplier records", "editing supplier records"):
            plan = recommend.decide(q, q, lookup)
            self.assertEqual(plan["route"], "admin")
            self.assertEqual(plan["seed"], "productivity tool")
            self.assertTrue(plan["mismatch"])
        q = "edit patient records"
        self.assertEqual(recommend.decide(q, q, lookup)["seed"], lookup(q))
        self.assertIn("Undo", decide("archiving supplier records")["interaction"])
        plan = decide("archive records without undo")
        self.assertEqual(plan["route"], "admin")
        self.assertNotIn("interaction", plan)
        plan = decide("scheduler landing page")
        self.assertEqual((plan["route"], plan["seed"]), ("marketing", "Calendar & Scheduling App"))

    def test_advice_is_optional_and_from_the_local_corpus(self):
        recommend.vocabulary()
        with tempfile.TemporaryDirectory() as tmp, patch.object(recommend, "UPSTREAM", Path(tmp)):
            self.assertNotIn("interaction", decide("archive records"))
            path = Path(tmp) / "data/ux-guidelines.csv"
            path.parent.mkdir()
            path.write_text("Issue,Do\nUndo for Reversible Actions,Sample advice\n", encoding="utf8")
            self.assertEqual(decide("archive records")["interaction"], "Sample advice")

    def test_render_cli_and_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/design.py"),
                   "system", "team schedule, replace shifts", "-p", "Shift"]
            for opts in ([], ["--persist", "-o", tmp, "--page", "排班", "--page", "预约"]):
                r = subprocess.run(cmd + opts, cwd=tmp, capture_output=True, encoding="utf8", timeout=90)
                self.assertEqual(r.returncode, 0, r.stderr)
                root = Path(tmp) / "design-system/shift"
                text = (root / "MASTER.md").read_text("utf8") if opts else r.stdout
                self.assertIn("Schedule / Agenda", text)
                self.assertIn("390px", text)
                self.assertNotIn("Social proof", text)
                self.assertEqual(text.count("UX (ux-guidelines.csv)"), 1)
            self.assertIn("chronological list", (root / "pages/排班.md").read_text("utf8"))
            self.assertIn("Appointment Booking", (root / "pages/预约.md").read_text("utf8"))
            r = subprocess.run(cmd + ["--tokens", "dtcg"], cwd=tmp, capture_output=True,
                               encoding="utf8", timeout=90)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIsInstance(json.loads(r.stdout), dict)
