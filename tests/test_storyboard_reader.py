import csv
from datetime import time, timedelta
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from openpyxl import Workbook


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "read_storyboard_xlsx.py"


class StoryboardReaderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "storyboard.xlsx"

    def run_reader(self, path, *options):
        before = hashlib.sha256(path.read_bytes()).digest()
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), str(path), *options],
            capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(before, hashlib.sha256(path.read_bytes()).digest())
        return result

    def run_workbook(self, tables, *options):
        book = Workbook()
        book.remove(book.active)
        for name, rows in tables.items():
            sheet = book.create_sheet(name)
            for row in rows:
                sheet.append(row)
        book.save(self.path)
        return self.run_reader(self.path, *options)

    def test_column_order_headers_and_total_rows(self):
        rows = [
            ("场景说明",),
            ("镜号", "时长", "画面", "旁白"),
            ("01", "8秒", "主角推门", "欢迎来到现场"),
            ("合计", 90, None, None),
            ("镜号", "时长", "画面", "旁白"),
            ("【史实核对】", None, None, "参考资料"),
        ]
        expected = self.run_workbook({"分镜": rows})
        reordered = self.run_workbook(
            {"分镜": [(row[0], row[2], row[3], row[1]) if len(row) == 4 else row for row in rows]},
        )
        for run in (expected, reordered):
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("TOTAL duration: 8s", run.stdout)
            self.assertIn("narration chars: 6", run.stdout)
            self.assertIn("镜 01（第 3 行）", run.stdout)

    def test_uses_speech_window_and_keeps_spoken_text_after_cue(self):
        run = self.run_workbook({"分镜": [
            ("镜号", "时长", "可用口播时长", "台词"),
            ("01", 6, 1, "（轻声）请各位嘉宾现在入场"),
            ("02", 9, None, "（环境音）"),
        ]})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("9 字 / 1s 口播窗口 = 9.00 字/秒 | 口播超载", run.stdout)
        self.assertIn("narration chars: 9", run.stdout)
        self.assertIn("镜 02（第 3 行） | 名义时间轴 6–15s", run.stdout)
        self.assertNotIn("0 字 /", run.stdout)

    def test_can_change_rate_without_changing_the_density(self):
        run = self.run_workbook({"分镜": [
            ("镜号", "时长", "台词"),
            ("01", 1, "今晚准时见"),
        ]}, "--speech-rate", "6")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("= 5.00 字/秒", run.stdout)
        self.assertNotIn("口播超载", run.stdout)

    def test_positive_seconds_excel_time_and_clock_formats(self):
        run = self.run_workbook({"分镜": [
            ("镜号", "时长"), ("01", 4), ("02", "８ｓ"), ("03", "0:08.5"),
            ("04", time(0, 0, 7)), ("05", timedelta(seconds=3.5)), ("06", "0:01:15"),
        ]})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("TOTAL duration: 106s", run.stdout)
        self.assertIn("口播未统计", run.stdout)

    def test_bad_time_missing_shot_and_uncached_formula_fail_without_a_false_total(self):
        run = self.run_workbook({"分镜": [
            ("分镜号", "时长", "画面"),
            ("01", 3, "有效镜头"), ("02", "随剪", "缺秒数"), ("03", "=2+2", "未缓存"),
            (None, None, "缺镜号"), ("04", False, "错误格式"), ("05", "00:60", "错误时码"),
            ("06", 2, "时长已知，起止点未知"),
        ]})
        self.assertEqual(run.returncode, 2)
        self.assertIn("已知时长小计: 5s | 总时长待核", run.stdout)
        self.assertIn("镜 06（第 8 行） | 名义时间轴待核", run.stdout)
        for row in range(3, 8):
            self.assertIn(f"第 {row} 行", run.stdout)
        self.assertNotIn("TOTAL duration", run.stdout)

    def test_invalid_speech_window_preserves_known_shot_duration(self):
        run = self.run_workbook({"分镜": [
            ("镜号", "时长", "可用口播时长", "旁白"),
            ("01", 2, 3, "不能挤掉表演停顿"),
        ]})
        self.assertEqual(run.returncode, 2)
        self.assertIn("TOTAL duration: 2s", run.stdout)
        self.assertIn("镜 01（第 2 行）的可用口播时间无法判定", run.stdout)

    def test_combined_column_precedes_duplicate_separate_speech(self):
        run = self.run_workbook({"分镜": [
            ("镜号", "时长", "旁白", "台词", "台词/旁白"),
            ("01", 3, "海浪袭来", "快走", "海浪袭来。快走！"),
            ("02", 2, "全员撤离", "跟我来", None),
        ]})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("narration chars: 13", run.stdout)

    def test_skips_cover_sheet_and_keeps_alternate_cuts_separate(self):
        sheets = {
            "说明": [("版本登记",)],
            "剪法 A": [("镜号", "时长"), ("01", 8)],
            "剪法 B": [("镜号", "时长"), ("01", 9)],
        }
        run = self.run_workbook(sheets)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.count("TOTAL duration"), 2)
        self.assertIn("TOTAL duration: 8s", run.stdout)
        self.assertIn("TOTAL duration: 9s", run.stdout)
        self.assertNotIn("TOTAL duration: 17s", run.stdout)
        self.assertNotIn("=== SHEET: 说明", run.stdout)

        run = self.run_workbook(sheets, "剪法 B")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.count("TOTAL duration"), 1)
        self.assertIn("TOTAL duration: 9s", run.stdout)

    def test_cannot_silently_choose_between_duplicate_or_missing_headers(self):
        duplicate = self.run_workbook({"分镜": [("镜号", "时长", "镜头时长"), ("01", 6, 8)]})
        self.assertEqual(duplicate.returncode, 2)
        self.assertIn("表头有多列可解释为时长", duplicate.stdout)
        self.assertNotIn("TOTAL duration", duplicate.stdout)
        missing = self.run_workbook({"分镜": [("镜号", "画面"), ("01", "起镜")]})
        self.assertEqual(missing.returncode, 2)
        self.assertIn("未找到同时包含镜号与时长的表头", missing.stderr)

    def test_three_example_tables(self):
        examples = {
            "documentary": (10, "镜 02（第 3 行）", "4–6s", 22),
            "advertisement": (15, "镜 02（第 3 行）", "4–9s", 7),
            "aigc-short": (10, "镜 02（第 3 行）", "3–7s", 12),
        }
        for name, (duration, marker, timeline, count) in examples.items():
            with self.subTest(name=name):
                path = ROOT / "examples" / f"{name}.csv"
                with path.open(encoding="utf-8-sig", newline="") as file:
                    rows = list(csv.reader(file))
                xlsx = self.run_workbook({"分镜": rows})
                csv_result = self.run_reader(path)
                for run in (xlsx, csv_result):
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertIn(f"TOTAL duration: {duration}s", run.stdout)
                    shot = next(line for line in run.stdout.splitlines() if line.startswith(marker))
                    self.assertIn(f"名义时间轴 {timeline} | {count} 字 /", shot)
                    self.assertEqual("口播超载" in shot, name != "advertisement")

    def test_bom_and_ragged_row_in_csv(self):
        path = self.path.with_suffix(".csv")
        path.write_text("画面,镜号,时长,旁白\n开场,01,3\n进入,02,2,欢迎入场\n", encoding="utf-8-sig")
        run = self.run_reader(path)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("TOTAL duration: 5s", run.stdout)
        self.assertIn("narration chars: 4", run.stdout)

    def test_malformed_csv_is_rejected(self):
        path = self.path.with_suffix(".csv")
        path.write_text('镜号,时长,旁白\n01,3,"引号未闭合', encoding="utf-8")
        run = self.run_reader(path)
        self.assertEqual(run.returncode, 2)
        self.assertIn("无法读取 CSV", run.stderr)
        self.assertNotIn("TOTAL duration", run.stdout)


if __name__ == "__main__":
    unittest.main()
