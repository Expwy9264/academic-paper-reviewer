# Academic Paper Reviewer v4

对论文全文、预印本或指定科研主张作独立审查。入口为 [SKILL.md](SKILL.md)。默认使用完整评审，支持学科定制、快速评估和目标刊评估。

[送外审前的编辑初筛](references/editorial-screen.md)分别检查联合假设、意义、跨领域可读性与版面。可用于识别仅靠润色无法修复的选题问题。

公开版 4.1.0。可按需设置[目标院校和研究方向](references/profile.md)。

## 使用示例

- 初步诊断。“用 academic-paper-reviewer 快速评估这篇稿件，找出最可能改变投稿决定的一项核查。”
- 完整评审。“独立审查全文，逐项复核主要结果和最近文献，并按当前这版稿件比较合适的期刊。”
- 目标刊评估。“按我指定期刊的官方录用标准评估这份稿件，区分通用必改项和该刊特有的要求。”

## 与论文制作技能配合

用 paper-revision-loop v5 处理连续版本时，选择带有 `APR_PROTOCOL_V4` 标记的本技能目录。制作脚本分别发起技术、原创性及期刊适配评审，再由编辑进程综合当轮意见。独立评审只接收本版稿件和随文证据，可按稿件信息检索公开文献。协调者负责跨版本核对和作者侧材料。

- [可读性审查](references/editorial-accessibility-audit.md)从两类读者的角度检查文章能否传达核心贡献。
- [期刊比较](references/journal-comparison-template.md)按同稿证据比较实际投稿前景、领域认可、剩余工作和转投代价。
- [复核清单](references/review-checklist.md)逐项核对学术与编辑障碍。
- [完整报告](references/review-report-template.md)给出主张依据、异议、必要修改和可检验的下一步。

模拟意见供投稿决策使用。期刊真实决定以编辑部正式通知为准。
