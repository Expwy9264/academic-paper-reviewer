# Academic Paper Reviewer & Paper Revision Loop

Two Codex plugins for independent academic review and evidence-based manuscript revision. The guides and default prompts are in Chinese.

两个插件配套使用。独立评审检查技术结论、原创性、适用条件、研究意义与可读性。论文制作负责整理实际反馈、修订稿件、比较期刊和准备投稿材料。

## 最新版本

| 安装顺序 | 插件 | 版本 | 安装包 | 源码与说明 |
| --- | --- | --- | --- | --- |
| 1 | Academic Paper Reviewer | 4.1.0 | [下载评审插件 ZIP](v4/academic-paper-reviewer-plugin.zip?raw=true) | [评审入口](v4/academic-paper-reviewer/SKILL.md) |
| 2 | Paper Revision Loop | 5.1.0 | [下载制作插件 ZIP](paper-revision-loop/v5/paper-revision-loop-plugin.zip?raw=true) | [制作入口](paper-revision-loop/v5/paper-revision-loop/SKILL.md) |

按顺序分别导入两个 ZIP，保持压缩包内的目录结构不变。可以用 [SHA256SUMS](SHA256SUMS) 核对下载文件。使用流程见[配套使用说明](paper-revision-loop/v5/使用说明.md)。

## 自定义目标读者

两个插件均不预设目标院校和研究方向。可以在请求中指定，也可以复制[空白配置](paper-revision-loop/v5/paper-revision-loop/references/profile.example.json)到本地非公开目录，填写 `target_institutions` 和 `research_fields` 两个字符串数组。只填一项或全部留空都可以。

将环境变量 `PAPER_PROFILE` 指向该文件，或在制作插件的 `venue_compare.py init` 命令中添加 `--profile` 和文件路径。配置只用于非盲选刊和读者分析。详见[配置说明](paper-revision-loop/v5/paper-revision-loop/references/profile.md)。

## 使用要点

- **评审 v4** 先判断一项工作能否进入外审，分别检查限制条件是否能同时成立、实际或理论意义、跨领域读者复述和正文版面。详见[编辑初筛](v4/academic-paper-reviewer/references/editorial-screen.md)。
- **制作 v5** 默认一次集中修订，必要时再补正一次。保留旧版与独立盲评，按真实反馈检查修复效果。停止修订不代表达到投稿要求。详见[修订与停点](paper-revision-loop/v5/paper-revision-loop/references/editorial-workflow.md)。
- **本地运行** 参阅 [Windows 操作手册](paper-revision-loop/v5/paper-revision-loop/references/runbook.md)。自动化脚本需要 Python 3.10+ 和本机已登录的 Codex CLI。公开版默认把新项目放在用户主目录的 `PaperSubmissions` 下。可用 `PAPER_REVISION_ROOT` 或 `--root` 指定其他位置。用 `ACADEMIC_PAPER_REVIEWER_SKILL` 指向评审插件的 `SKILL.md`，或直接传入 `--reviewer`。

使用独立评审前请确认你有权向所用模型提供稿件内容。审稿进程会向模型发送清洁稿，查新与选刊可检索公开资料。请把未公开的稿件、作者信息和编辑来信留在项目的非公开工作目录，勿提交到公开仓库。

模拟评审仅用于研究与投稿准备。实际录用以编辑部的正式通知为准。
