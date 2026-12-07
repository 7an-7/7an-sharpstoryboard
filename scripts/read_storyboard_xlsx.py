#!/usr/bin/env python3
"""只读解析分镜头脚本 xlsx：打印全表内容并统计时长与旁白字数。

用法：python read_storyboard_xlsx.py <xlsx路径> [sheet名]
- 名义总时长：累加"时长"列（支持 "8s" / "8秒" / "8" 格式）
- 旁白字数：旁白列去标点后计数（跳过以（开头的舞台指示）
- 口播估算：按 4.5 字/秒 舒适上限折算
纪律：只读，不写入、不改动原文件。
"""
import sys
import re
import openpyxl


def parse_duration(text):
    t = str(text).strip().lower().rstrip("s秒")
    try:
        return float(t)
    except ValueError:
        return 0.0


def clean_narration(text):
    return re.sub(r"[，。；：、！？—\"“”\s]", "", str(text))


def main():
    if len(sys.argv) < 2:
        print("用法：python read_storyboard_xlsx.py <xlsx路径> [sheet名]")
        sys.exit(1)
    path = sys.argv[1]
    sheet = sys.argv[2] if len(sys.argv) > 2 else None
    wb = openpyxl.load_workbook(path, data_only=True)
    sheets = [wb[sheet]] if sheet else wb.worksheets

    total = 0.0
    narr_chars = 0
    for ws in sheets:
        print(f"=== SHEET: {ws.title} | dims: {ws.dimensions} ===")
        for row in ws.iter_rows():
            vals = [str(c.value).replace("\n", " / ") if c.value is not None else "" for c in row]
            if not any(v.strip() for v in vals):
                continue
            print("ROW%02d |" % row[0].row, " || ".join(vals))
            if len(vals) > 1:
                total += parse_duration(vals[1])
            if len(vals) > 3:
                narr = vals[3].strip()
                if narr and not narr.startswith("（"):
                    narr_chars += len(clean_narration(narr))

    spoken = narr_chars / 4.5
    print(f"\nTOTAL duration: {total:.0f}s = {int(total // 60)}min {total % 60:.0f}s")
    print(f"narration chars: {narr_chars} | est spoken @4.5c/s: {spoken:.0f}s")
    if total > 0:
        print(f"narration density: {narr_chars / total:.2f} 字/秒名义时长")


if __name__ == "__main__":
    main()
