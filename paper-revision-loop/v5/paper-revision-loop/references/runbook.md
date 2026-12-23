# Windows 操作手册

Python 3.10+，使用标准库。每个 PowerShell 命令检查退出码再向下执行。$skillEntry 为本次载入的制作技能 SKILL.md 绝对路径。$reviewer 取已安装的、正文含 `APR_PROTOCOL_V4` 的 `academic-paper-reviewer/SKILL.md`，优先插件 v4。若同名旧版遮蔽新版，将环境变量 `ACADEMIC_PAPER_REVIEWER_SKILL` 设为已安装的 v4 入口绝对路径。手动指定 `$reviewer` 也可以。独立进程使用本机已登录的 Codex CLI，默认使用隔离环境下的 CLI 默认模型，回执记录请求型号与不同的会话 ID。需要改用已授权的其他型号时可传 `--model`，并说明变更。并发受限可传 `--jobs 1` 顺序完成四个独立会话。

```powershell
$skill = Split-Path -LiteralPath $skillEntry
$versions = Join-Path $skill 'scripts\versions.py'
$blind = Join-Path $skill 'scripts\blind_review.py'
$publication = Join-Path $skill 'scripts\publication.py'
$root = if ($env:PAPER_REVISION_ROOT) { $env:PAPER_REVISION_ROOT } else { Join-Path $HOME 'PaperSubmissions' }
if ($env:ACADEMIC_PAPER_REVIEWER_SKILL) { $reviewer = $env:ACADEMIC_PAPER_REVIEWER_SKILL }
if (-not $reviewer -or -not (Test-Path -LiteralPath $reviewer -PathType Leaf)) {
    throw '请将 $reviewer 设为 academic-paper-reviewer v4 的 SKILL.md 绝对路径'
}
```

## 先判断是续作还是新稿

`$project` 是论文所有 vN 的共同父目录。对已有项目先只读执行以下命令。它按数值排序并核对整条历史，返回最近封存版、未封存草稿、前次目标及下一步。先看项目下 `publication/event-*.json` 的实际状态和来信，已正式接收的项目无需继续模拟，已投稿的项目避免重复投递。

```powershell
python -B -X utf8 $versions status --project $project
```

开版前按[修订额度与真实反馈](editorial-workflow.md)检查 `action`、剩余额度及上次结论。`pause` 时停止自动续版。若确有文件可核的新依据，使用 `$round = python -B -X utf8 $versions resume --project $project --reopen $note`，其中 `$note` 是版本外 JSON 的绝对路径。`next` 同样接受该参数。若已有草稿直接接回。`revisions_left` 以最近封存版计算，包含未封存草稿占用的那一次。

确认需要继续工作后执行。若已有未封存草稿就接回该稿，保留所有在做的修改。若只有已封存版本，则新建下一版，独立复制其 `submission`，新建空 `records`。旧版 `next --previous <已封存版>` 仍可用，已有草稿时请用 `resume`。同稿仅运行一个协调者。在新旧技能换代时先等旧进程完成，再刷新状态。

```powershell
$round = python -B -X utf8 $versions resume --project $project
if ($LASTEXITCODE -ne 0) { throw '请先核对项目状态' }
$package = Join-Path $round 'submission'
```

- `paper-revision-loop/2` 计划的目标和问题列表原样继承。旧回执不具备新版初筛证据，不能借原有 PASS 放行。更早的 `LEGACY_REPORT` 是可读取的旧版。旧回执原样保留。接续时将上一版尚未关闭的实质问题在 `records/changes.md` 中逐条列明。新版计划自动带入一个旧档核查项，拆出各条仍然有效的问题，写入独立 ID 和证据。核实完毕再关闭汇总项。
- `pending_receipt` 为真时，先核对未封存草稿的报告是否完整及与稿件相符。有效新版回执继续归档。过期、失败或旧协议记录保留为历史证据，新回执在版本外暂存；封存时脚本将冲突的旧记录按指纹归入本版 `records/attempts`。
- 发现历史清单损坏、版本断号、多个草稿时停写并定位差异。全无清单的非标准老项目先核对最新可信稿，经确认后在独立暂存区用该稿作为新链的起点，并在作者记录写明原目录与版次。禁止伪造旧清单。
- 新论文无需运行 `resume`。在独立暂存目录建立 `$package` 指向的 `submission`，把完整初稿和学术附件放入 `submission/paper`。不要让初稿所在目录充当新项目的上级目录。

## 生成盲审输入

1. `$stage` 指向本次专用的稳定暂存目录，例如工作根 `.制作暂存` 下为该项目分配的独立子目录。创建目录后在中断恢复时复用路径。`$paper` 只含读者看到的学术文件，源码和行政材料放在 `submission` 的其他位置。`$view` 和 `$receipt` 位于投稿包和所有 vN 之外。每次实质修改给使用中的回执、计划和视图分配新文件名或暂存目录。
2. 从最终稿生成完整 UTF-8 `paper.md`，含所有公式、表格、引用、附录与有意义的补充证据。LaTeX 展开各章节和文献，Word 或 PDF 需提取后对照渲染页，核对关键符号与页序。必要图像按顺序命名为 `image-001.png`、`image-002.jpg` 等，支持 png、jpg、webp。在正文标图号。稿件本身就是干净的 `paper.md` 与编号图片时用 `$view = $paper`。其他视图文件会被拒绝。
3. 排除隐藏评语、修订痕迹、私有路径、旧报告、投稿信和申请记录。检查稿件源码与交付 PDF、读者所见与盲审视图的对应关系。哈希只能验证文件未变化。完整数据或软件包留作独立复现，向审稿人提供可阅读的相关内容、运行证据和限制。不要用无意义的二进制转码文本替代核验。
4. 为核对读感，建议把匿名首页、关键方法页和最密正文页按页码标作渲染样本，与学术图片区分。不得夹带评语。没有渲染样本则盲评无法确认版式，须由协调者在真实文件独立核查。每个修改版在送审前完成 `records/changes.md`。明确修过的内容、位置和验证办法。对比全历史杜绝换行、重排、恢复旧稿等重复抽审。确认审评所需材料已齐，再从实际稿件目录执行。

```powershell
$paper = Join-Path $package 'paper'
$receipt = Join-Path $stage 'review.json'
$plan = Join-Path $stage 'plan.json'
python -B -X utf8 $blind --paper $paper --view $view --reviewer $reviewer --out $receipt
```

脚本单独启动三个盲评进程再启动编辑。请求禁用记忆、插件、历史导入、Shell 执行与子代理。脚本核对 CLI 事件。部分版本把网页搜索包装成 exec 事件，仅当有成对的网页检索且无其他未授权事件时兼容。事件摘要不能证明内部执行细节。技术角色仅依据稿件推导，其余角色可以独立检索公开资料。在中性临时目录运行，前三个进程互不可见。编辑仅额外收到本轮的三份意见。已有 vN 草稿首次完成完整评审即在 `records/review.json` 固定回执，不再改学术文件。送审前在暂存区留精确副本，误改后先保存差异到版本外，再按指纹恢复送审稿、封存及检查额度。完整评审后即使改暂存路径也复用本版回执。已完成角色按输入、评审方法、任务和模型缓存于暂存区的 `.review-work`，技术故障修复后重复同一命令。已完成回执可复用，严禁以改模型或换目录挑选好评。

- 旧协议最近封存稿尚无 `/3` 评审且本次确需升级评审时，可在新版本中登记一次协议升级，说明原因后送审同一稿。不得为升级而重写已有结论。
- 同一新版交付稿仅调整选刊、非学术附件或外部核验时，`$receipt` 直接取上一封存版的 `records/review.json`，复用原审稿结果并注明理由。
- 若转投只改变版式，逐项比较原稿与重新排版的完整正文、公式、图表、文献和附录，重新检查可读性，将比对报告保存在新版本记录中。计划生成命令追加 `--layout-evidence` 和对应的核验依据，沿用上一版学术回执，当前包另行绑定并裁决。出现任何学术变化或无法确认等价时，重新生成实际全文和页图复评。

## 计划和封存

先完成最终投稿包。**新稿**用以下命令导出本次计划。

```powershell
python -B -X utf8 $versions plan --package $package --review $receipt --out $plan
```

**已有项目**改用下列命令，带入上一版未关闭事项。

```powershell
python -B -X utf8 $versions plan --round $round --review $receipt --out $plan
```

按[计划字段、本人贡献与投稿记录](evidence.md)核查并填写 `$plan`。它绑定回执和全部投稿包的指纹。如果只改了投稿信等行政附件，保留旧计划并导出新计划重新确认。不能直接改指纹。**新稿**执行以下命令，目录由初审期刊和原题决定。

```powershell
$round = python -B -X utf8 $versions create --root $root --package $package --review $receipt --plan $plan
if ($LASTEXITCODE -ne 0) { throw '请核对初审回执和目标目录' }
```

**已有项目**在当轮目录执行下列封存命令。

```powershell
python -B -X utf8 $versions seal --round $round --review $receipt --plan $plan
```

两种路径最后都必须核验并读取行动建议。

```powershell
python -B -X utf8 $versions verify --round $round
Get-Content -Raw -Encoding utf8 -LiteralPath (Join-Path $round 'records\plan.json')
```

`submission/` 是交付材料，`records/review.md` 含综合报告和三个角色的原始意见，`records/review.json` 保存结构化结论与指纹，`records/plan.json` 保存本版取舍、未结事项和下一步。`manifest.json` 为该版校验清单。只有出现清单且校验通过才视为封存成功。失败时保留有效材料并修复，禁止修改已封存版。
