# 分镜锐评助手

手里有一份分镜表，想知道哪里讲不清、哪些镜头最该先改、改完能不能交给制作？这个 Skill 会按镜号给你意见。它适合已经把画面、台词或旁白拆到每个镜头的脚本。

比如，你要求广告在开场 3 秒内看清产品，但第一镜拍了 4 秒海景。它会指出问题在第 01 镜，建议把产品提前到第一镜，并告诉你改完只看前 3 秒该检查什么。

## 怎么用

1. [下载 Skill 并解压](https://github.com/7an-7/7an-sharpstoryboard/archive/refs/heads/main.zip)。如果你的 AI 助手支持添加 Skill，把项目文件夹整个添加进去。也可以让能读取项目文件的助手先读 [SKILL.md](SKILL.md)。
2. 发给助手你的分镜表。Excel、CSV 和带分镜表格的 Word 文件都可以。表里最好有镜号、时长、画面和台词或旁白。
3. 顺带说一下你最在意什么。比如成片要多长、产品必须几秒内出现，或某个镜头只能生成一次。

**第一次审稿**

> 帮我锐评这份分镜。告诉我最该先改的三处，标出镜号，给一个能直接照着改的办法。

**改完再审一遍**

> 这是修改稿和上轮意见。帮我逐条确认哪些改好了，还有什么会影响交付。

如果你想要 Word 版修改意见，也可以在提问时一起说明。

## 没有自己的分镜表？试试这三个例子

- [广告分镜](examples/advertisement.csv)里，产品到开场 4 秒后才出现，晚于要求的前 3 秒。
- [纪录片分镜](examples/documentary.csv)里，一句“全国第一”没有注明出处，还有一段长旁白要在 2 秒内说完。
- [AI 短片分镜](examples/aigc-short.csv)里，角色的蓝围巾下一镜变成了红色，一秒钟里还塞进了 12 个字。

<details>
<summary>想自己算总时长和台词速度？</summary>

电脑要有 Python 3.9 或更高版本。在解压后的项目文件夹里，先用自带的广告例子试一下。

```bash
python -X utf8 scripts/read_storyboard_xlsx.py examples/advertisement.csv
```

如果要检查自己的 Excel 文件，先安装依赖，再把命令里的 `我的分镜.xlsx` 换成你的文件名或路径。

```bash
python -m pip install -r requirements.txt
python -X utf8 scripts/read_storyboard_xlsx.py "我的分镜.xlsx"
```

这个小工具只读取表格。它会把每个镜头的起止时间列出来，并提醒哪一镜可能说不完。最后能不能说完，按实际语速试读一遍就知道。

</details>
