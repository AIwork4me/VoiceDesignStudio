# 声音案例库 · Voice Gallery

你想让谁来讲这段话，又希望听众听完有什么感受？每个文件夹是一份声音设计，打开即可看场景、复制描述、试听样音。

| 应用场景 | 适合声音 | 描述 | Sample audio |
| --- | --- | --- | --- |
| GPU 技术短视频 | 女工程师，轻声提问，像同事在身边讲解 | [像同事聊天](engineer-conversation/) | [试听固定样音 · 14.48 秒](engineer-conversation/sample.wav) |
| 一分半技术讲解 · 推荐 | 同一位女工程师，按场景、原理、转折分三段 | [三段原稿与一致性对照](engineer-90s/) | [试听成片 · 89.86 秒](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-90s/sample.mp3) |
| 天文馆亲子导览 | 温暖的普通话女声，中低音，语速舒缓 | [八分钟前的阳光](planetarium-guide/) | [试听合成样音 · 12.72 秒](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/planetarium-guide/sample.mp3) |
| 本地 AI / 技术讲解短视频 | **男攻城狮 · 优先用**，已听审的中文科技讲解角色；不是作者真人 | [男攻城狮 · 本机首选](male-engineers/) | [试听固定样音 · 6.24 秒](male-engineers/sample.wav) |

| 较长技术讲解 · 仅声纹探索 | **讲解版男攻城狮**：用户略偏好 L01，尚未全面验收 | [L01 可复现案例](lecturer-male-engineers/) | [试听固定样音 · 48.16 秒](lecturer-male-engineers/sample.wav) |

## 提交一份案例

1. Fork 仓库。复制 [`_template/README.md`](_template/README.md) 到新文件夹，名称可以用 `museum-guide`、`morning-podcast` 这样的短名。
2. 写下**应用场景**、**适合声音**和可直接粘贴到工作室的**声音描述**。在 **Sample audio** 下填入样音文案和来源。
3. 同目录放一条 `sample.mp3` 或 `sample.wav`，推荐 10–30 秒干声。试听并检查作品、文案和文件元数据可以公开，再向 `main` 提交 Pull Request。

```text
voice-gallery/
└── museum-guide/
    ├── README.md
    └── sample.mp3
```

**只用网页也可以。** 在自己的 Fork 打开 `voice-gallery`，选 **Add file → Create new file**，输入 `museum-guide/README.md` 并粘贴模板。保存后进入该目录，用 **Add file → Upload files** 上传样音，最后选 **Contribute → Open pull request**。只需提交自己目录里的两个文件。

**使用 Git 的伙伴**可以在仓库根目录执行以下命令，把 `museum-guide` 换成自己的目录名。

```powershell
git switch -c gallery/museum-guide
Copy-Item -Recurse voice-gallery/_template voice-gallery/museum-guide
# 编辑 README.md 并放入 sample.mp3 或 sample.wav
git add -- voice-gallery/museum-guide
git diff --cached --stat
git commit -m "Add museum guide voice sample"
git push -u origin gallery/museum-guide
```

## 分享范围 · Sharing

样音会公开下载。请标明合成方式或录音授权，只提交有权按[仓库许可](../LICENSE)分享的内容。请勿上传私人录音、他人未经授权的声音、身份包、工作区或模型。提交前请阅读[隐私说明](../SECURITY.md)。

**English** · Copy the [template](_template/README.md) into a new folder. Describe the use case, desired voice and exact prompt. Include the script, source and one public `sample.mp3` or `sample.wav`. A clean 10–30 second clip works well. Submit just those two files in a PR. No GPU, code changes or index edits are needed.
