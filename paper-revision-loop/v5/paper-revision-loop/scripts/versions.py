"""Create and verify append-only manuscript rounds on Windows (Python 3.10+)."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path

import revision
from protocol import PROTOCOL, SUPPORTED, assess, digest, findings, validate_receipt


ROOT = Path(os.environ.get("PAPER_REVISION_ROOT") or Path.home() / "PaperSubmissions").expanduser()


@contextmanager
def writer(project):
    """The OS removes this exclusive Windows lock even if the writer is interrupted."""
    path = project / ".revision-writing.lock"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY)
    except FileExistsError:
        raise ValueError("已有协调者在写入此项目，请等待后重新查看 status") from None
    try:
        yield
    finally:
        os.close(fd)


def check_scratch(path):
    for parent in path.resolve().parents:
        if re.fullmatch(r"v[1-9]\d*", parent.name) and (
                (parent / "manifest.json").exists() or (parent / "submission").is_dir()):
            raise ValueError("请把暂存文件保存在所有 vN 版本目录之外")


def native_path(value):
    path = os.path.abspath(value)
    if os.name == "nt" and not path.startswith("\\\\?\\"):
        if path.startswith("\\\\"):
            path = "\\\\?\\UNC\\" + path[2:]
        else:
            path = "\\\\?\\" + path
    return Path(path)


def display_path(path):
    value = str(path)
    if value.startswith("\\\\?\\UNC\\"):
        return "\\\\" + value[8:]
    return value.removeprefix("\\\\?\\")


def check_plain(path):
    info = path.lstat()
    if path.is_symlink() or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"请先将链接或重解析点复制成普通文件：{path}")
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError(f"不支持的文件类型：{path}")


def inventory(folder, exclude=None):
    check_plain(folder)
    if not folder.is_dir():
        raise ValueError(f"需要文件夹：{folder}")
    result = {}
    def visit(directory):
        for path in sorted(directory.iterdir()):
            check_plain(path)
            name = path.relative_to(folder).as_posix()
            if path.is_dir():
                visit(path)
            elif name != exclude:
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                result[name] = digest.hexdigest()
    visit(folder)
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_once(path, text):
    """Publish a complete new file on the same volume, permitting an identical retry."""
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        temp = Path(scratch) / "data"
        temp.write_bytes(text.encode("utf-8"))
        try:
            temp.rename(path)  # Windows never replaces an existing destination.
        except FileExistsError:
            if path.read_bytes() != temp.read_bytes():
                raise ValueError(f"已有不同内容，已保留：{path}") from None


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def verify(folder):
    check_plain(folder)
    check_plain(folder / "manifest.json")
    expected = read_json(folder / "manifest.json")
    current = inventory(folder, exclude="manifest.json")
    if expected != current:
        changed = sorted(key for key in set(expected) | set(current) if expected.get(key) != current.get(key))
        raise ValueError("封存后内容发生变化：" + "、".join(changed))
    return read_json(folder / "records" / "review.json")


def rounds(project):
    check_plain(project)
    dirs = sorted((int(p.name[1:]), p) for p in project.iterdir() if re.fullmatch(r"v[1-9]\d*", p.name))
    for n, (number, folder) in enumerate(dirs, 1):
        check_plain(folder)
        if n != number or not folder.is_dir():
            raise ValueError(f"版本序列异常，请核对 v{n} 与 {folder.name}")
        if not (folder / "manifest.json").is_file() and number < len(dirs):
            raise ValueError(f"{folder.name} 尚未封存且已有后续版本，请先核对历史")
    return [folder for _, folder in dirs]


def history(project):
    for folder in rounds(project):
        if (folder / "manifest.json").is_file():
            yield folder, verify(folder)


def status(project):
    folders = rounds(project)
    if not folders:
        raise ValueError("目录中未发现 vN 项目")
    sealed = list(history(project))
    if not sealed:
        raise ValueError("没有可验证的旧版清单，请按操作说明导入非标准稿件")
    latest, receipt = sealed[-1]
    draft = folders[-1] if folders[-1] != latest else None
    if draft:
        inventory(draft)
        if not (draft / "submission" / "paper").is_dir():
            raise ValueError(f"{draft.name} 缺少 submission/paper，请核查未完成的复制")
    plan_file = latest / "records" / "plan.json"
    plan = read_json(plan_file) if plan_file.is_file() and receipt.get("protocol") in SUPPORTED else {}
    pause = revision.pause_reason(plan)
    return {"latest_sealed": latest.name, "draft": draft.name if draft else None,
            "action": "resume_draft" if draft else ("pause" if pause else "start_next"),
            "revisions_left": revision.remaining(plan), "pause_reason": pause,
            "issues": revision.unresolved(plan), "verified_versions": len(sealed),
            "simulation": receipt["decision"], "route": plan.get("route", "LEGACY_REPORT"),
            "last_target": plan.get("target_journal", receipt["journal"]),
            "pending_receipt": bool(draft and (draft / "records" / "review.json").is_file())}


def check_history(folder, paper_hashes, view_hashes, input_hash, reuse=None):
    if not re.fullmatch(r"v[1-9]\d*", folder.name) or rounds(folder.parent)[-1] != folder:
        raise ValueError("只能处理项目最后一个未封存版本")
    if (folder / "manifest.json").exists():
        raise ValueError("已封存目录只读，请通过 resume 续作")
    prior = list(history(folder.parent))
    if prior:
        revision.for_package(prior[-1][0],folder/"submission")
    if reuse and prior and prior[-1][1] == reuse and reuse.get("protocol") in SUPPORTED:
        return
    # A layout-only legacy round can carry the previous scientific receipt.
    # Compare the actual sealed package too, never grant a second /3 draw.
    upgrade=bool(prior and prior[-1][1].get("protocol")!=PROTOCOL
                 and inventory(prior[-1][0]/"submission"/"paper")==paper_hashes)
    for older, receipt in prior:
        same_paper = receipt.get("paper_sha256") == paper_hashes
        if upgrade and receipt.get("protocol")!=PROTOCOL:
            # A legacy review can be upgraded once on unchanged science.
            continue
        if same_paper or receipt.get("view_sha256") == view_hashes or receipt.get("input_sha256") == input_hash:
            raise ValueError(f"送审内容与 {older.name} 重复。仅改投或换排版时沿用相同交付稿和已有新版回执")


def make_plan(data, package, previous=None, layout_evidence=""):
    validate_receipt(data)
    carried = []
    prev_target = ""
    checks=revision.checks()
    last = None
    if previous:
        last = verify(previous)
        prev_target = last["journal"]
        if last.get("protocol") in SUPPORTED:
            prior = read_json(previous / "records" / "plan.json")
            prev_target = prior["target_journal"]
            checks["letter_items"]=[dict(row) for row in prior.get("letter_items",[])]
            carried = [dict(row) for row in prior["issues"]]
        else:
            carried.append({"id": previous.name + "-legacy", "priority": "P1",
                            "location": previous.name + "/records/review.md",
                            "problem": "核查旧版遗留必改项，逐条接入 changes.md",
                            "test": "列出每项旧意见、现稿位置、验证证据和未结项", "state": "OPEN", "evidence": ""})
    if data.get("protocol")!=PROTOCOL and last!=data:
        raise ValueError("旧协议仅可沿用上一版原回执，新评审需要 /3 协议")
    if layout_evidence and (not layout_evidence.strip() or last != data):
        raise ValueError("仅沿用上一版同稿意见时允许登记版式差异")
    if inventory(package / "paper") != data["paper_sha256"] and not layout_evidence:
        raise ValueError("回执与本版送审内容不匹配")
    prefix = "v1" if previous is None else f"v{int(previous.name[1:]) + 1}"
    issues = carried
    if last != data:
        for issue in findings(data):
            issues.append(dict(issue, id=prefix + "-" + issue["id"], state="OPEN", evidence=""))
    return {"cycle": revision.for_package(previous,package), **checks,
            "receipt_sha256": digest(data), "package_sha256": digest(inventory(package)),
            "previous_target": prev_target, "target_journal": data["journal"],
            "selection_reason": data["selection_reason"], "switch_reason": "", "venue_update": None,
            "layout_evidence": layout_evidence, "retarget_check": "",
            "view_check": "", "independent_check": "PENDING", "independent_evidence": "",
            "package_check": "PENDING", "package_evidence": "",
            "contribution_check": "PENDING", "contribution_evidence": "",
            "adjudication": "", "adjudication_evidence": "",
            "next_test": data["next_test"], "issues": issues}


def finalize_plan(plan, data, package, previous):
    baseline = make_plan(data, package, previous, plan.get("layout_evidence", ""))
    if plan.get("cycle") != baseline["cycle"]:
        raise ValueError("cycle 与历史修订额度不符")
    revision.validate_checks(plan)
    if any(not any(before["concern"]==now["concern"] for now in plan["letter_items"])
           for before in baseline["letter_items"]):
        raise ValueError("请保留并重新核对既往真实意见")
    for key in ("receipt_sha256", "package_sha256", "previous_target"):
        if plan.get(key) != baseline[key]:
            raise ValueError(f"{key} 与最新材料不符，请重新导出并核实计划")
    if not isinstance(plan.get("issues"), list):
        raise ValueError("请保留问题清单")
    for key in ("selection_reason", "next_test", "target_journal", "view_check"):
        if not str(plan.get(key) or "").strip():
            raise ValueError(f"请填写 {key}")
    changed = plan["previous_target"] and plan["previous_target"] != plan["target_journal"]
    if plan["target_journal"] != data["journal"] or changed:
        if not plan.get("switch_reason", "").strip():
            raise ValueError("请记录动态改投的证据、预期收益与调整代价")
    if changed and any(i["state"] != "OPEN" for i in baseline["issues"]) and not plan.get("retarget_check", "").strip():
        raise ValueError("换刊后须重新核对所有已关闭项的适用范围，重开相关问题并填写 retarget_check")
    for task in ("independent", "package", "contribution"):
        state = plan.get(task + "_check")
        if state not in ("PENDING", "PASS", "BLOCKED"):
            raise ValueError(f"无效检查状态：{task}")
        if state != "PENDING" and not plan.get(task + "_evidence", "").strip():
            raise ValueError(f"缺少核验依据：{task}")
    expected = {item["id"]: item for item in baseline["issues"]}
    seen = set()
    for row in plan["issues"]:
        key = row["id"]
        if not key.strip() or key in seen:
            raise ValueError("问题 ID 为空或重复")
        seen.add(key)
        for k in ("priority", "location", "problem", "test"):
            if not row[k].strip() or (key in expected and row[k] != expected[key][k]):
                raise ValueError(f"{key} 问题原文应完整保留")
        if row["state"] not in ("OPEN", "RESOLVED", "REBUTTED"):
            raise ValueError(f"{key} 处理状态无效")
        if row["state"] != "OPEN" and not row["evidence"].strip():
            raise ValueError(f"{key} 关闭或驳回需要复核依据")
    if not set(expected).issubset(seen):
        raise ValueError("原有必改项不能漏掉")
    return dict(plan, route=assess(data, plan))


def report_md(data, plan):
    header = [f"# {data['title']}", f"模拟编辑决定（{data['journal']}）：{data['decision']}",
              f"本版拟投：{plan['target_journal']}　|　下一步：{plan['route']}",
              revision.summary(data,plan), plan["selection_reason"], plan.get("switch_reason", ""), data["report"]]
    if plan.get("layout_evidence"):
        header.insert(3, "沿用上版学术评审，当前版式另行核对。"+plan["layout_evidence"])
    for role, review in data["reviews"].items():
        header.extend((f"## 独立评审原文 / {role}", review["report"]))
    return "\n\n".join(part.strip() for part in header if part.strip()) + "\n"


def archive_record(path, content):
    # Only unsealed drafts reach here. Retain prior failed attempts verbatim.
    if path.exists() and path.read_bytes() != content.encode("utf-8"):
        name = hashlib.sha256(path.read_bytes()).hexdigest()
        archived = path.parent / "attempts" / name / path.name
        archived.parent.mkdir(parents=True, exist_ok=True)
        if archived.exists() and archived.read_bytes() != path.read_bytes():
            raise ValueError("暂存回执冲突")
        if not archived.exists():
            shutil.copyfile(path, archived)
        if path.read_bytes() != archived.read_bytes():
            raise ValueError("暂存期间内容发生变化")
        with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
            staged = Path(scratch) / "data"
            staged.write_bytes(content.encode("utf-8"))
            os.replace(staged, path)
    else:
        write_once(path, content)


def seal(folder, receipt, plan_file):
    data = read_json(receipt)
    validate_receipt(data)
    manifest = folder / "manifest.json"
    if manifest.exists():
        if verify(folder) != data:
            raise ValueError("已封存的评审不可替换")
        archived = read_json(folder / "records" / "plan.json")
        if archived != dict(read_json(plan_file), route=archived["route"]):
            raise ValueError("已封存的计划不可替换")
        return
    inventory(folder)
    package = folder / "submission"
    check_history(folder, data["paper_sha256"], data["view_sha256"], data["input_sha256"], reuse=data)
    records = folder / "records"
    pending=records / "review.json"
    if pending.is_file():
        bound=read_json(pending)
        if bound.get("protocol")==PROTOCOL and bound!=data:
            raise ValueError("本版已完成独立评审，不能替换回执")
    previous = None
    if folder.name != "v1":
        previous = folder.with_name(f"v{int(folder.name[1:]) - 1}")
        if not (records / "changes.md").read_text(encoding="utf-8-sig").strip():
            raise ValueError("需要实际修改或核查记录")
    plan = finalize_plan(read_json(plan_file), data, package, previous)
    records.mkdir(exist_ok=True)
    archive_record(records / "review.json", json_text(data))
    archive_record(records / "review.md", report_md(data, plan))
    archive_record(records / "plan.json", json_text(plan))
    if digest(inventory(package)) != plan["package_sha256"]:
        raise ValueError("请检查封存期间的投稿包变化")
    write_once(manifest, json_text(inventory(folder)))
    verify(folder)


def project_name(journal, title):
    if not journal.strip():
        raise ValueError("初审未推荐可命名项目的期刊，请检查原报告")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "－", f"{journal.strip()}-{title.strip()}").rstrip(" .")
    if re.match(r"(?i)^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", name):
        name = "_" + name
    encoded = name.encode("utf-16-le")
    if len(encoded) > 510:
        suffix = "-" + hashlib.sha256(encoded).hexdigest()[:12]
        name = encoded[:510 - 2 * len(suffix)].decode("utf-16-le", errors="ignore").rstrip(" .") + suffix
    return name


def create(root, package, receipt, plan_file):
    data = read_json(receipt)
    validate_receipt(data)
    before = inventory(package)
    destination = root / project_name(data["journal"], data["title"])
    if destination.exists():
        raise FileExistsError(f"同名项目已存在，请核实项目身份再续作：{destination}")
    if root.resolve().is_relative_to(package.resolve()):
        raise ValueError("项目根目录不能位于源投稿包内")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix=".build-") as scratch:
        project = Path(scratch) / "project"
        first = project / "v1"
        shutil.copytree(package, first / "submission", copy_function=shutil.copyfile)
        if before != inventory(first / "submission"):
            raise ValueError("复制期间投稿包发生变化，请重试")
        seal(first, receipt, plan_file)
        project.rename(destination)
    return destination / "v1"


def next_round(previous,reopen=None):
    match = re.fullmatch(r"v([1-9]\d*)", previous.name)
    if not match:
        raise ValueError("请选择已封存的 vN 目录")
    if rounds(previous.parent)[-1] != previous:
        raise ValueError("已存在后续版本，请使用 status 和 resume")
    verify(previous)
    revision.next_cycle(previous,reopen)
    destination = previous.with_name(f"v{int(match[1]) + 1}")
    if destination.exists():
        raise FileExistsError(f"下一版已存在，请检查并续作：{destination}")
    with tempfile.TemporaryDirectory(dir=previous.parent, prefix=".build-") as scratch:
        draft = Path(scratch) / "draft"
        shutil.copytree(previous / "submission", draft / "submission", copy_function=shutil.copyfile)
        if inventory(previous / "submission") != inventory(draft / "submission"):
            raise ValueError("投稿包副本校验失败")
        verify(previous)
        (draft / "records").mkdir()
        if reopen is not None:
            write_once(draft / "records" / "reopen.json", json_text(reopen))
        draft.rename(destination)
    return destination


def resume(project,reopen=None):
    info = status(project)
    if info["draft"]:
        if reopen is not None:
            stored=project / info["draft"] / "records" / "reopen.json"
            if not stored.is_file() or read_json(stored)!=reopen:
                raise ValueError("已有未封存草稿，不能另开一轮或替换依据")
        return project / info["draft"]
    return next_round(project / info["latest_sealed"],reopen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "resume"):
        entry=cmds.add_parser(command)
        entry.add_argument("--project", type=native_path, required=True)
        if command=="resume":
            entry.add_argument("--reopen",type=native_path)
    create_cmd = cmds.add_parser("create")
    create_cmd.add_argument("--root", type=native_path, default=native_path(ROOT))
    create_cmd.add_argument("--package", type=native_path, required=True)
    next_parser=cmds.add_parser("next")
    next_parser.add_argument("--reopen",type=native_path)
    next_parser.add_argument("--previous", type=native_path, required=True)
    plan_cmd = cmds.add_parser("plan")
    origin = plan_cmd.add_mutually_exclusive_group(required=True)
    origin.add_argument("--round", type=native_path)
    origin.add_argument("--package", type=native_path)
    plan_cmd.add_argument("--out", type=native_path, required=True)
    plan_cmd.add_argument("--layout-evidence", default="", help="仅版式变化时，填写逐项等价核验记录")
    seal_cmd = cmds.add_parser("seal")
    seal_cmd.add_argument("--round", type=native_path, required=True)
    for command in (create_cmd, seal_cmd):
        command.add_argument("--plan", type=native_path, required=True)
    for command in (create_cmd, seal_cmd, plan_cmd):
        command.add_argument("--review", type=native_path, required=True)
    cmds.add_parser("verify").add_argument("--round", type=native_path, required=True)
    args = parser.parse_args()
    reopen=None
    if getattr(args,"reopen",None):
        reopen=read_json(args.reopen)
        if not isinstance(reopen,dict):
            raise ValueError("请提供重启记录 JSON 对象")
    if args.command == "status":
        print(json_text(status(args.project)))
    elif args.command == "resume":
        with writer(args.project):
            print(display_path(resume(args.project,reopen)))
    elif args.command == "plan":
        previous = None
        package = args.package
        if args.round:
            info = status(args.round.parent)
            if info["draft"] != args.round.name:
                raise ValueError("请选择当前未封存草稿")
            package = args.round / "submission"
            previous = args.round.parent / info["latest_sealed"]
        if args.out.resolve().is_relative_to(package.resolve()):
            raise ValueError("计划须暂存于投稿包之外")
        check_scratch(args.out)
        plan = make_plan(read_json(args.review), package, previous, args.layout_evidence)
        write_once(args.out, json_text(plan))
        print(display_path(args.out))
    elif args.command == "create":
        print(display_path(create(args.root, args.package, args.review, args.plan)))
    elif args.command == "next":
        with writer(args.previous.parent):
            print(display_path(next_round(args.previous,reopen)))
    elif args.command == "seal":
        with writer(args.round.parent):
            seal(args.round, args.review, args.plan)
        print(read_json(args.round / "records" / "plan.json")["route"])
    else:
        data = verify(args.round)
        print(f"SHA-256 OK | {data['decision']} | {data['editorial_status']}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
