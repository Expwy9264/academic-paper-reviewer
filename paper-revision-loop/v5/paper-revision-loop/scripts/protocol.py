"""Structured contract for three independent assessments and a handling editor."""

import hashlib
import json
import re


DECISIONS = ("Accept", "Minor Revision", "Major Revision", "Reject")
EDITORIAL = ("PASS", "BLOCKED", "INSUFFICIENT MATERIAL")
TECHNICAL = ("VERIFIED", "PLAUSIBLE", "UNVERIFIED", "INCORRECT")
NOVELTY = ("SUPPORTED", "UNCERTAIN", "INSUFFICIENT")
ROLES = ("technical", "novelty", "venue")
PREVIOUS = "paper-revision-loop/2"
PROTOCOL = "paper-revision-loop/3"
SUPPORTED = (PROTOCOL, PREVIOUS)
TEXT = {"type": "string"}


def choice(values):
    return {"type": "string", "enum": list(values)}


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def many(item):
    return {"type": "array", "items": item}


FINDING = record(priority=choice(("P0", "P1", "P2", "P3")), location=TEXT, problem=TEXT, test=TEXT)
CLAIM = record(claim=TEXT, location=TEXT, status=choice(TECHNICAL), evidence=TEXT)
COMPARISON = record(prior=TEXT, difference=TEXT, evidence=TEXT)
VENUE = record(journal=TEXT, feasibility=TEXT, standing=TEXT, effort=TEXT, evidence=TEXT,
               availability=choice(("OPEN", "CLOSED", "UNKNOWN")), decision=choice(DECISIONS))
COMMON = dict(report=TEXT, decision=choice(DECISIONS), required=many(FINDING))
OLD_SCHEMAS = {
    "technical": record(**COMMON, claims=many(CLAIM)),
    "novelty": record(**COMMON, comparisons=many(COMPARISON), novelty_status=choice(NOVELTY)),
    "venue": record(**COMMON, candidates=many(VENUE), editorial_status=choice(EDITORIAL)),
    "editor": record(**COMMON, title=TEXT, journal=TEXT, editorial_status=choice(EDITORIAL),
                     technical_status=choice(TECHNICAL), novelty_status=choice(NOVELTY),
                     selection_reason=TEXT, dissent=TEXT, next_test=TEXT),
}


QUALITY = choice(("SUPPORTED", "GAP", "UNKNOWN"))
PREMISES = record(kind=choice(("RESTRICTED","GENERAL")), status=QUALITY, family=TEXT,
                  joint_test=TEXT, baseline=TEXT)
SIGNIFICANCE = record(path=choice(("PRACTICAL","THEORETICAL","BOTH","UNSHOWN")),
                      status=QUALITY, source=TEXT, without=TEXT, consequence=TEXT, limit=TEXT)
READER = record(status=QUALITY, retelling=TEXT, example=TEXT, body_trace=TEXT, friction=TEXT,
                layout=choice(("CLEAR","BLOCKED","UNSEEN")), layout_evidence=TEXT)
DESK = record(decision=choice(("SEND","HOLD_RESEARCH","HOLD_WRITING","HOLD_SCOPE","NEED_EVIDENCE")),
              reason=TEXT, minimum_change=TEXT, test=TEXT)
EXTRA = dict(technical=dict(premises=PREMISES), novelty=dict(significance=SIGNIFICANCE),
             venue=dict(reader=READER), editor=dict(desk=DESK))
SCHEMAS = {role:record(**schema["properties"],**EXTRA[role]) for role,schema in OLD_SCHEMAS.items()}


def screen_route(data):
    if data.get("protocol") != PROTOCOL:
        return "LEGACY_REPORT"
    tech=data["reviews"]["technical"]["premises"]
    value=data["reviews"]["novelty"]["significance"]
    reader=data["reviews"]["venue"]["reader"]
    ruling=data["desk"]["decision"]
    if (tech["status"]!="SUPPORTED" or value["status"]!="SUPPORTED" or value["path"]=="UNSHOWN"
            or ruling in ("HOLD_RESEARCH","NEED_EVIDENCE")):
        return "RESEARCH"
    if reader["status"]!="SUPPORTED" or reader["layout"]=="BLOCKED" or ruling=="HOLD_WRITING":
        return "REVISE"
    if ruling=="HOLD_SCOPE":
        return "COMPARE_VENUES"
    return "PASS"


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def check(value, spec, path):
    kind = spec["type"]
    if kind == "object":
        if not isinstance(value, dict) or set(value) != set(spec["required"]):
            raise ValueError(f"{path} 缺少字段或包含额外字段")
        for key, subspec in spec["properties"].items():
            check(value[key], subspec, f"{path}.{key}")
    elif kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path} 必须是列表")
        for index, item in enumerate(value):
            check(item, spec["items"], f"{path}[{index}]")
    elif not isinstance(value, str) or not value.strip() or ("enum" in spec and value not in spec["enum"]):
        raise ValueError(f"{path} 缺少有效内容")


def validate_role(role, answer, schemas=SCHEMAS):
    check(answer, schemas[role], role)
    if len(answer["report"].strip()) < 80:
        raise ValueError(f"{role} 报告不完整")
    if role == "technical" and not answer["claims"]:
        raise ValueError("缺少核心主张核验")
    if role == "novelty" and not answer["comparisons"]:
        raise ValueError("缺少先行工作比较或检索限制说明")
    if role == "venue":
        names = [item["journal"].strip().casefold() for item in answer["candidates"]]
        if not names or len(set(names)) != len(names):
            raise ValueError("缺少独立候选刊或存在重名项")


def validate_receipt(data):
    if not isinstance(data, dict) or data.get("protocol") not in SUPPORTED:
        raise ValueError("请用论文制作 v5 与评审 v4。旧版单进程回执只读")
    schemas=SCHEMAS if data["protocol"]==PROTOCOL else OLD_SCHEMAS
    roles = data.get("reviews", {})
    if not isinstance(roles, dict) or set(roles) != set(ROLES):
        raise ValueError("必须有三份独立评审")
    runs = data.get("runs", {})
    sessions = set()
    for role in schemas:
        result = roles[role] if role in ROLES else {k: data.get(k) for k in schemas[role]["properties"]}
        validate_role(role, result, schemas)
        run = runs.get(role, {})
        if not run.get("thread_id") or not run.get("requested_model") or run.get("answer_sha256") != digest(result):
            raise ValueError(f"{role} 的进程记录缺失或内容不匹配")
        sessions.add(run["thread_id"])
    if len(sessions) != 4:
        raise ValueError("独立评审及编辑必须使用四个不同会话")
    if data["journal"] not in [row["journal"] for row in roles["venue"]["candidates"]]:
        raise ValueError("编辑选择的期刊不在本轮比较中")
    for field in ("reviewer_method_sha256", "input_sha256"):
        if not re.fullmatch("[0-9a-f]{64}", str(data.get(field, ""))):
            raise ValueError(f"缺少 {field}")
    if not data.get("paper_sha256") or not data.get("view_sha256"):
        raise ValueError("缺少原稿或盲审视图指纹")


def venue_for(data, target, update):
    if update is not None:
        check(update, record(journal=TEXT, feasibility=TEXT, standing=TEXT, effort=TEXT, evidence=TEXT,
                             availability=choice(("OPEN", "CLOSED", "UNKNOWN"))), "venue_update")
        if target != update["journal"]:
            raise ValueError("补充选刊证据须对应实际目标")
        return update
    for candidate in data["reviews"]["venue"]["candidates"]:
        if target == candidate["journal"]:
            return candidate
    raise ValueError("实际投稿目标须取自本轮同稿比较，新增候选须补做选刊评估")


def findings(data):
    # Keep all dissent. An editor's favorable vote must not erase a reported flaw.
    for role, result in [*data["reviews"].items(), ("editor", data)]:
        for i, issue in enumerate(result["required"], 1):
            yield {"id": f"{role}-{i}", **issue}


def assess(data, plan):
    """Return the next action. No simulated outcome can set an actual publication status."""
    target = venue_for(data, plan["target_journal"], plan.get("venue_update"))
    reviews = data["reviews"]
    technical = {c["status"] for c in reviews["technical"]["claims"]}
    technical.add(data["technical_status"])
    novelty = {data["novelty_status"], reviews["novelty"]["novelty_status"]}
    if technical != {"VERIFIED"} or novelty != {"SUPPORTED"}:
        return "RESEARCH"
    gate=screen_route(data)
    if gate=="LEGACY_REPORT":
        return "LEGACY_REPORT"
    if gate=="COMPARE_VENUES" and plan["target_journal"]!=data["journal"]:
        gate="PASS"  # a different journal still needs documented adjudication
    if gate!="PASS":
        return gate
    if plan.get("letter_check")=="BLOCKED":
        return "LETTER_CHECK"
    if any(plan.get(key)=="BLOCKED" for key in ("reader_check","body_check","layout_check")):
        return "READING_CHECK"
    if plan.get("progress")=="STALLED":
        return "ADJUDICATE"
    if target["availability"] != "OPEN":
        return "COMPARE_VENUES"
    if not re.search(r"https?://", target["evidence"]):
        return "CHECK_SOURCES"
    if data["editorial_status"] != "PASS" or reviews["venue"]["editorial_status"] != "PASS":
        return "REVISE"
    if any(item["state"] == "OPEN" for item in plan["issues"]):
        return "REVISE"
    if not all(plan[k] == "PASS" for k in ("independent_check", "package_check", "contribution_check")):
        return "AUTHOR_TASKS"
    if any(plan.get(key)!="PASS" for key in ("reader_check","body_check","layout_check")):
        return "READING_CHECK"
    if plan.get("letter_check") not in ("PASS","NONE"):
        return "LETTER_CHECK"
    votes = [r["decision"] for r in reviews.values()] + [data["decision"], target.get("decision")]
    dossier = [*reviews.values(), data]
    disputed = any(re.search(r"\b(?:NOT READY|INCORRECT|UNVERIFIED)\b|P0\s+(?:open|unresolved)", r["report"], re.I)
                   for r in dossier)
    if (data["journal"] != plan["target_journal"] or disputed or plan.get("venue_update") or plan.get("layout_evidence")
            or any(v in ("Reject", "Major Revision") for v in votes)
            or len(reviews["venue"]["candidates"]) < 2):
        if plan.get("adjudication", "").strip() and plan.get("adjudication_evidence", "").strip():
            return "AUTHOR_CONFIRMATION"
        return "ADJUDICATE"
    return "AUTHOR_CONFIRMATION"
