"""Append-only revision budgets and evidence. No model or file writes here."""
from protocol import PROTOCOL, digest
import json

LIMIT = 2
TRIGGERS = ("EDITOR_FEEDBACK","NEW_RESULT","AUTHOR_SCOPE")

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def prior_plan(folder):
    if not folder:
        return {}
    f = folder/"records"/"plan.json"
    return read(f) if f.is_file() else {}

def remaining(plan):
    return max(0, LIMIT - plan.get("cycle",{}).get("used",0))

def pause_reason(plan):
    if "cycle" not in plan:
        return ""
    if plan.get("progress")=="STALLED":
        return "没有新的判别证据，停止同类改写"
    if remaining(plan)==0:
        return "本轮已完成集中修订和一次补正，停止自动续版"
    if plan.get("route")=="AUTHOR_CONFIRMATION":
        return "本轮已交作者确认，停止自动续版"
    return ""

def check_reopen(previous, restart):
    if not isinstance(restart,dict) or restart.get("after")!=previous.name:
        raise ValueError("重启记录必须绑定上一封存版 after")
    if restart.get("trigger") not in TRIGGERS:
        raise ValueError("请注明新来信、实质新结果或作者明确的新要求")
    for k in ("evidence","change","test"):
        if not isinstance(restart.get(k),str) or not restart[k].strip():
            raise ValueError("重启记录缺少 "+k)
    fingerprint=digest([restart[k].strip() for k in ("trigger","evidence","change","test")])
    for old in previous.parent.glob("v[0-9]*/records/plan.json"):
        # Compare only prior sealed rounds, never the draft being retried.
        parent=old.parents[1]
        if (parent/"manifest.json").is_file() and read(old).get("cycle",{}).get("trigger_sha256")==fingerprint:
            raise ValueError("相同的重启依据已经使用")
    return fingerprint

def next_cycle(previous,restart=None):
    if previous is None:
        if restart is not None:
            raise ValueError("初稿不需要重启记录")
        return {"base":"v1","used":0,"limit":LIMIT}
    plan=prior_plan(previous)
    if restart is not None:
        return {"base":previous.name,"used":1,"limit":LIMIT,
                "trigger_sha256":check_reopen(previous,restart)}
    reason=pause_reason(plan)
    if reason:
        raise ValueError(reason+"。保留所有问题，只有实质新依据才用 --reopen")
    old=plan.get("cycle",{})
    return {"base":old.get("base",previous.name),"used":old.get("used",0)+1,"limit":LIMIT}

def for_package(previous,package):
    if not previous:
        return next_cycle(None)
    note=package.parent/"records"/"reopen.json"
    if note.is_file():
        info=read(note)
        if not isinstance(info,dict):
            raise ValueError("重启记录格式错误")
        return next_cycle(previous,info)
    return next_cycle(previous)

def checks():
    return dict(reader_check="PENDING",reader_evidence="",body_check="PENDING",body_evidence="",
                layout_check="PENDING",layout_evidence_note="",
                letter_check="PENDING",letter_evidence="",letter_items=[],progress="UNKNOWN",progress_evidence="")

def validate_checks(plan):
    for key in ("reader","body","layout","letter"):
        value=plan.get(key+"_check")
        allowed=("PENDING","PASS","BLOCKED")+(("NONE",) if key=="letter" else ())
        if value not in allowed:
            raise ValueError(f"请核查 {key}_check")
        field="layout_evidence_note" if key=="layout" else key+"_evidence"
        if value!="PENDING" and not str(plan.get(field) or "").strip():
            raise ValueError("请补写 "+field)
    items=plan.get("letter_items")
    if not isinstance(items,list) or (items and plan["letter_check"]=="NONE"):
        raise ValueError("有真实反馈时必须记录处理状态")
    if plan["letter_check"]=="PASS" and not items:
        raise ValueError("真实反馈通过需要逐条对照")
    for row in items:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k].strip()
                for k in ("concern","change","location","test")):
            raise ValueError("逐项列出真实疑虑、本次改变、证据位置和核验结果")
        if row.get("state") not in ("OPEN","RESOLVED","REBUTTED"):
            raise ValueError("反馈状态错误")
        if plan["letter_check"]=="PASS" and row["state"]=="OPEN":
            raise ValueError("真实反馈尚有未结项")
    progress=plan.get("progress")
    if progress not in ("UNKNOWN","ADVANCED","STALLED"):
        raise ValueError("未知进展类型")
    if plan["cycle"]["used"]>0 and progress=="UNKNOWN":
        raise ValueError("续版请明确本次的实质进展或停滞原因")
    if progress!="UNKNOWN" and not str(plan.get("progress_evidence") or "").strip():
        raise ValueError("需要记录对照证据或停滞原因")

def unresolved(plan):
    # Report a compact view without erasing disagreements or historical evidence.
    rows=[i for i in plan.get("issues",[]) if i["state"]=="OPEN"]
    return {"open":len(rows),"closed":len(plan.get("issues",[]))-len(rows),
            "p0_p1":[i["id"] for i in rows if i["priority"] in ("P0","P1")]}

def summary(data,plan):
    items=unresolved(plan)
    used=plan["cycle"]["used"]
    msg=["## 交付前核查",f"本轮修订 {used}/{LIMIT}，未结 {items['open']} 项，已处理 {items['closed']} 项。"]
    if data.get("protocol")==PROTOCOL:
        desk=data["desk"]
        msg.extend((f"模拟初筛 {desk['decision']}。{desk['reason']}",
                    "最小动作　"+desk["minimum_change"],"验收　"+desk["test"]))
    else:
        msg.append("历史评审没有新版初筛记录，不视为已通过。")
    msg.extend([f"首页复述 {plan['reader_check']}　{plan['reader_evidence']}",
                f"正文复述 {plan['body_check']}　{plan['body_evidence']}",
                f"版面 {plan['layout_check']}　{plan['layout_evidence_note']}",
                f"真实反馈 {plan['letter_check']}　{plan['letter_evidence']}"])
    if plan["progress"]!="UNKNOWN":
        msg.append(f"进展 {plan['progress']}　{plan['progress_evidence']}")
    if pause_reason(plan):
        msg.append(pause_reason(plan)+"。保留现有学术结论与待办。")
    return "\n\n".join(msg)
