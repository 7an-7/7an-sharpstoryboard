#!/usr/bin/env python3
"""Read a storyboard workbook and report shot lengths and speech density."""

import argparse
from dataclasses import dataclass, field
from datetime import time, timedelta
import math
import re
import sys
import unicodedata
from zipfile import BadZipFile


HEADER_NAMES = {
    "shot": {"镜号", "镜头号", "分镜号", "镜头编号", "镜头序号", "分镜编号", "序号", "shot", "shotid"},
    "duration": {"时长", "时长秒", "镜头时长", "镜头时长秒", "名义时长", "名义时长秒",
                 "预计时长", "预计时长秒", "秒数", "duration", "durationsec", "durations"},
    "window": {"口播时长", "口播时长秒", "可用口播时长", "可用口播时长秒", "台词时长",
               "旁白时长", "speechduration"},
    "combined": {"旁白台词", "台词旁白", "台词与旁白", "旁白与台词", "声音文案"},
    "speech": {"旁白", "台词", "对白", "解说", "解说词", "口播", "口播文案", "口播稿",
               "旁白文案", "配音", "narration", "dialogue", "voiceover"},
    "picture": {"画面", "画面内容", "画面说明", "画面描述", "镜头内容", "visual", "picture"},
}
HEADER_KIND = {name: kind for kind, names in HEADER_NAMES.items() for name in names}
NON_SHOT_LABELS = {"小计", "合计", "总计", "汇总", "总时长", "合计时长", "分镜合计",
                   "说明", "备注", "史实核对", "信源登记"}
LEADING_CUE = re.compile(r"^\s*(?:[(（][^()（）]*[)）]|\[[^\[\]]*\]|【[^】]*】)\s*")
SECONDS = re.compile(r"(?:\d+(?:\.\d+)?|\.\d+)\s*(?:s|秒)?")
CLOCK = re.compile(r"(?:(\d+):)?(\d+):(\d{2}(?:\.\d+)?)")


def normalize(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", str(value)).casefold())


def present(value):
    return value is not None and str(value).strip() != ""


def cell_at(row, index):
    return row[index] if index < len(row) else None


def parse_duration(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        seconds = float(value)
    elif isinstance(value, timedelta):
        seconds = value.total_seconds()
    elif isinstance(value, time):
        seconds = value.hour * 3600 + value.minute * 60 + value.second + value.microsecond / 1e6
    else:
        raw = unicodedata.normalize("NFKC", str(value)).strip().casefold()
        clock = CLOCK.fullmatch(raw)
        if clock:
            hours, minutes, remainder = clock.groups()
            if float(remainder) >= 60 or (hours is not None and int(minutes) >= 60):
                return None
            seconds = int(hours or 0) * 3600 + int(minutes) * 60 + float(remainder)
        elif SECONDS.fullmatch(raw):
            seconds = float(raw.rstrip("s秒"))
        else:
            return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def clean_narration(text):
    spoken = []
    for line in str(text).splitlines():
        while cue := LEADING_CUE.match(line):
            line = line[cue.end():]
        spoken.extend(char for char in line if char.isalnum())
    return "".join(spoken)


def header_columns(row):
    columns = {}
    for index, value in enumerate(row):
        kind = HEADER_KIND.get(normalize(value))
        if kind:
            columns.setdefault(kind, []).append(index)
    return columns if "shot" in columns and "duration" in columns else None


def print_row(row_number, row):
    values = [str(value).replace("\n", " / ") if value is not None else "" for value in row]
    print(f"ROW{row_number:02d} |", " || ".join(values))


@dataclass
class Report:
    duration: float = 0.0
    shots: int = 0
    narration_chars: int = 0
    duration_missing: bool = False
    speech_known: bool = False
    issues: list[str] = field(default_factory=list)


def inspect_shot(row_number, row, columns, rate, report):
    raw_id = cell_at(row, columns["shot"][0])
    first_value = next((value for value in row if present(value)), None)
    if normalize(raw_id) in NON_SHOT_LABELS or normalize(first_value) in NON_SHOT_LABELS:
        return
    if header_columns(row):
        return

    raw_seconds = cell_at(row, columns["duration"][0])
    combined = [cell_at(row, index) for index in columns.get("combined", [])]
    speech_cells = ([value for value in combined if present(value)] or
                    [cell_at(row, index) for index in columns.get("speech", [])])
    if not present(raw_id):
        picture_cells = [cell_at(row, index) for index in columns.get("picture", [])]
        if any(present(value) for value in [raw_seconds, *speech_cells, *picture_cells]):
            report.duration_missing = True
            report.issues.append(f"第 {row_number} 行有分镜内容，但缺少镜号")
        return

    shot = f"镜 {raw_id}（第 {row_number} 行）"
    report.shots += 1
    seconds = parse_duration(raw_seconds)
    if seconds is None:
        report.duration_missing = True
        report.issues.append(f"{shot}的时长缺失或无法解析，公式须有缓存值")
    else:
        report.duration += seconds

    if not report.speech_known:
        return
    count = sum(len(clean_narration(value)) for value in speech_cells if present(value))
    report.narration_chars += count
    if not count:
        return

    raw_window = cell_at(row, columns["window"][0]) if "window" in columns else None
    window = parse_duration(raw_window) if present(raw_window) else seconds
    if window is None or (seconds is not None and window > seconds):
        report.issues.append(f"{shot}的可用口播时间无法判定")
        return

    density = count / window
    flag = " | 口播超载" if density > rate else ""
    basis = "口播窗口" if present(raw_window) else "镜头时长"
    print(f"{shot} | {count} 字 / {window:g}s {basis} = {density:.2f} 字/秒{flag}")


def inspect_sheet(sheet, rate):
    rows = enumerate(sheet.iter_rows(values_only=True), start=1)
    preamble = []
    for row_number, row in rows:
        if not any(present(value) for value in row):
            continue
        preamble.append((row_number, row))
        columns = header_columns(row)
        if columns:
            break
    else:
        return None

    print(f"=== SHEET: {sheet.title} ===")
    for row_number, row in preamble:
        print_row(row_number, row)

    report = Report(speech_known="speech" in columns or "combined" in columns)
    for kind, label in (("shot", "镜号"), ("duration", "时长"), ("window", "口播时长")):
        if len(columns.get(kind, [])) > 1:
            report.issues.append(f"表头有多列可解释为{label}，请标明要用的一列")
    if report.issues:
        report.duration_missing = True
        return report

    for row_number, row in rows:
        if any(present(value) for value in row):
            print_row(row_number, row)
            inspect_shot(row_number, row, columns, rate, report)
    if not report.shots:
        report.duration_missing = True
        report.issues.append("表头下没有可核算的镜头")
    return report


def print_report(report, rate):
    if report.duration_missing:
        print(f"已知时长小计: {report.duration:g}s | 总时长待核")
    else:
        print(f"TOTAL duration: {report.duration:g}s")
    if report.speech_known:
        print(f"narration chars: {report.narration_chars} | "
              f"est spoken @{rate:g}c/s: {report.narration_chars / rate:.2f}s")
        if not report.duration_missing:
            print(f"narration density: {report.narration_chars / report.duration:.2f} 字/秒名义时长")
    else:
        print("未识别到口播列，口播未统计")
    for issue in report.issues:
        print(f"待核 | {issue}")


def main():
    parser = argparse.ArgumentParser(description="按表头只读核算分镜 XLSX 的时长和逐镜口播密度")
    parser.add_argument("path", help="XLSX 文件路径")
    parser.add_argument("sheet", nargs="?", help="工作表名，省略时逐张检查可见工作表")
    parser.add_argument("--speech-rate", type=float, default=4.5,
                        help="口播预警阈值，默认 4.5 字/秒")
    args = parser.parse_args()
    if not math.isfinite(args.speech_rate) or args.speech_rate <= 0:
        parser.error("--speech-rate 必须是有限正数")

    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError:
        parser.exit(2, "缺少 openpyxl，请先安装 requirements.txt 中的依赖。\n")

    try:
        workbook = load_workbook(args.path, read_only=True, data_only=True)
    except (OSError, BadZipFile, InvalidFileException) as error:
        parser.exit(2, f"无法读取工作簿：{error}\n")

    report_count = 0
    has_issues = False
    try:
        if args.sheet and args.sheet not in workbook.sheetnames:
            parser.exit(2, f"找不到工作表 {args.sheet!r}。可用工作表："
                           f"{', '.join(workbook.sheetnames)}\n")
        sheets = ([workbook[args.sheet]] if args.sheet else
                  [sheet for sheet in workbook.worksheets if sheet.sheet_state == "visible"])
        for sheet in sheets:
            report = inspect_sheet(sheet, args.speech_rate)
            if report is not None:
                report_count += 1
                has_issues |= bool(report.issues)
                print_report(report, args.speech_rate)
    finally:
        workbook.close()

    if not report_count:
        parser.exit(2, "未找到同时包含镜号与时长的表头，请核对工作表和列名。\n")
    return 2 if has_issues else 0


if __name__ == "__main__":
    sys.exit(main())
