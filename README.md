# 7an-sharpstoryboard

对已经拆到镜头的脚本做编导评审，提供逐镜问题、修改验收条件和可复核的定稿建议。入口是 [SKILL.md](SKILL.md)。将整个 `7an-sharpstoryboard` 目录放进宿主的 Skills 目录，或在支持直接读取文件的助手中提供该目录。Word 和文件回写能力取决于宿主是否提供相应工具。

## 快速开始

- 首轮评审示例：“锐评这份广告分镜。15 秒，品牌和产品要在前 3 秒看清。按镜号给我最重要的三条修改和验收条件。”
- 复审示例：“按上轮意见复核 v2，列出哪条已经解决、哪条还卡定稿。”
- 手动核算 XLSX 时，需要 Python 3.9+。在项目目录运行：

```bash
python -m pip install -r requirements.txt
python scripts/read_storyboard_xlsx.py sample.xlsx
python scripts/read_storyboard_xlsx.py sample.xlsx "分镜" --speech-rate 4.0
python -B -m unittest discover -s tests -v
```

XLSX 校验器支持带常见列名的表。表头至少含“镜号”和“时长”或其常见别名，列顺序可变。时长支持正数秒数、`8s`、`8秒`、`MM:SS`、`H:MM:SS` 以及 Excel 正数时间和时长。公式使用工作簿已保存的缓存。校验器读到各镜头后分别输出逐镜口播密度与每张表的已知时间，避免将多个备选版本叠加。

独立的旁白和台词列会合计。同一镜同时填写合并口播列与独立列时，按合并列统计。字数以字母、数字和汉字为近似，忽略标点、空白和行首括号内的表演提示。默认每秒 4.5 字仅用于预警；只有标注了口播时长才以实际窗口计算，否则以该镜时长估算。命中超载仍返回 0，退出码 2 表示输入无法读取、找不到分镜表或存在需要核对的数据。

## 可复跑示例

三个虚构 CSV 用于手工跑评审。XLSX 回归测试会用相同的 CSV 行生成临时工作簿。

| 示例 | 应查到的内容 |
| --- | --- |
| [纪录片](examples/documentary.csv) | 01 镜的“全国第一”无出处，需核实后才能放行；02 镜的口播超长 |
| [广告](examples/advertisement.csv) | 第 4 秒才出现产品，错过前 3 秒的硬约束；03 镜一次塞入三项行动 |
| [AIGC 短片](examples/aigc-short.csv) | 01→02 的围巾连续性，02 镜多主体交互的可生成性，03 镜缺接动作和可剪余量 |
