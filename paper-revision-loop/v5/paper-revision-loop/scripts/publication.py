"""Append evidence of actual journal events to a project. Never sends or submits files."""

import argparse
from datetime import date
import hashlib
import re

from versions import check_plain, json_text, native_path, read_json, verify, write_once, writer


TRANSITIONS = {
    None: {"SUBMITTED"},
    "SUBMITTED": {"UNDER_REVIEW", "REVISION_REQUESTED", "REJECTED", "ACCEPTED", "WITHDRAWN"},
    "UNDER_REVIEW": {"REVISION_REQUESTED", "REJECTED", "ACCEPTED", "WITHDRAWN"},
    "REVISION_REQUESTED": {"RESUBMITTED", "REJECTED", "ACCEPTED", "WITHDRAWN"},
    "RESUBMITTED": {"UNDER_REVIEW", "REVISION_REQUESTED", "REJECTED", "ACCEPTED", "WITHDRAWN"},
    "REJECTED": {"SUBMITTED"},
    "WITHDRAWN": {"SUBMITTED"},
    "ACCEPTED": set(),
}
EVENTS = sorted(set(TRANSITIONS) - {None})


def log_event(folder, event, journal, manuscript_id, day, evidence):
    if not re.fullmatch(r"v[1-9]\d*", folder.name):
        raise ValueError("请选择已封存的实际投稿版本")
    verify(folder)
    project = folder.parent
    if not journal.strip() or not manuscript_id.strip():
        raise ValueError("请填写期刊和稿号或真实回执编号")
    if date.fromisoformat(day) > date.today():
        raise ValueError("真实事件日期不能晚于今天")
    check_plain(evidence)
    if not evidence.is_file() or not evidence.stat().st_size:
        raise ValueError("需要真实回执或编辑部决定文件")
    if any(evidence.resolve().is_relative_to(p.resolve()) for p in project.glob("v[0-9]*") if p.is_dir()):
        raise ValueError("请从版本目录外提供真实回执，独立于模拟评审材料")
    ledger = project / "publication"
    ledger.mkdir(exist_ok=True)
    check_plain(ledger)
    entries = sorted(ledger.glob("event-*.json"))
    last = read_json(entries[-1]) if entries else {}
    previous = last.get("event")
    sha = hashlib.sha256(evidence.read_bytes()).hexdigest()
    item = {"event": event, "date": day, "journal": journal.strip(), "manuscript_id": manuscript_id.strip(),
            "version": folder.name, "evidence_sha256": sha, "source_file": evidence.name,
            "manifest_sha256": hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest()}
    if last == item:
        return last
    if event not in TRANSITIONS[previous] or day < last.get("date", ""):
        raise ValueError("状态或日期顺序不符，请对照编辑部来信核实")
    if event != "SUBMITTED":
        if item["journal"] != last["journal"]:
            raise ValueError("在途稿件的期刊不一致")
        if event != "RESUBMITTED" and (manuscript_id != last["manuscript_id"] or folder.name != last["version"]):
            raise ValueError("稿号和版本应对应最近一次正式提交")
    if event == "ACCEPTED" and any(read_json(p)["evidence_sha256"] == sha for p in entries):
        raise ValueError("接收须用单独的编辑部正式接收通知")
    write_once(ledger / f"event-{len(entries) + 1:06d}.json", json_text(item))
    return item


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", type=native_path, required=True)
    parser.add_argument("--event", choices=EVENTS, required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--manuscript-id", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--evidence", type=native_path, required=True)
    parser.add_argument("--confirmed", action="store_true", required=True,
                        help="已核对真实期刊文件、日期、稿号、版本和状态")
    args = parser.parse_args()
    try:
        with writer(args.round.parent):
            result = log_event(args.round, args.event, args.journal, args.manuscript_id, args.date, args.evidence)
        print(json_text(result))
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error))
