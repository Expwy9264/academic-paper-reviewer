"""Coordinator-only journal comparison. Read existing evidence, never edit reviews or send papers."""
import os
import argparse
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
from protocol import PROTOCOL, SUPPORTED, screen_route, digest, validate_receipt
from versions import check_scratch, display_path, json_text, native_path, read_json, write_once

AXES = ("fit", "bar", "peer", "reach", "ease")
PRESETS = {"均衡": (45,40,15), "发表优先": (60,25,15), "读者优先": (30,55,15)}
ACTIVE = {"SUBMITTED", "UNDER_REVIEW", "REVISION_REQUESTED", "RESUBMITTED"}
END = {"REJECTED", "WITHDRAWN"}
EVENTS = ACTIVE | END | {"ACCEPTED", "UNKNOWN", "NOT_SUBMITTED"}
MODES = {"OPEN", "CLOSED", "UNKNOWN"}
LIMIT = {"CLEAR","UNKNOWN","BLOCKED","BREAKTHROUGH"}
LABELS = {"fit":"范围与先例","bar":"现稿与门槛","peer":"同行认可","reach":"目标读者","ease":"执行便利"}

def require(condition, msg):
    if not condition:
        raise ValueError(msg)

def present(x):
    return isinstance(x,str) and bool(x.strip())

def canonical(name):
    return " ".join(name.casefold().split()).replace("&","and")

def from_ledger(project):
    if not project:
        return None
    require(project.is_dir(), "项目目录无效")
    files = sorted((project/"publication").glob("event-*.json"))
    if not files:
        return None
    entries = [read_json(p) for p in files]
    last = entries[-1]
    require(last.get("event") in ACTIVE | END | {"ACCEPTED"} and present(last.get("journal")),
            "真实投稿登记异常，请先核对")
    return {"state":last["event"], "journal":last["journal"], "source":files[-1].name,
            "event_hash":digest(last), "rejected":[e["journal"] for e in entries if e["event"]=="REJECTED"]}

def row(name="",availability="UNKNOWN"):
    return dict(journal=name,availability=availability,gate="UNKNOWN",policy_url="",resubmit_evidence="",
                comparator_url="",metrics="",risk="",switch_if="",
                **{k:{"grade":None,"basis":""} for k in AXES})

def normalize_profile(data):
    keys=("target_institutions","research_fields")
    require(isinstance(data,dict) and not set(data).difference(keys),"仅支持 target_institutions 和 research_fields")
    result={}
    for key in keys:
        values=data.get(key,[])
        require(isinstance(values,list) and all(isinstance(x,str) and x.strip() and x.isprintable() for x in values),
                f"{key} 应为非空名称组成的列表，可留空数组")
        result[key]=list(dict.fromkeys(x.strip() for x in values))
    return result

def read_profile(path):
    if not path:
        return normalize_profile({})
    path=native_path(path)
    require(not any(p.name.casefold()=="submission" for p in path.resolve().parents),
            "配置须保存在投稿包之外")
    return normalize_profile(read_json(path))

def describe_profile(profile):
    return "目标院校　"+("、".join(profile["target_institutions"]) or "未指定")+"　研究方向　"+("、".join(profile["research_fields"]) or "按本稿主题")

def seed(review, ledger=None, profile=None):
    candidates = review.get("reviews",{}).get("venue",{}).get("candidates",[])
    rows=[row(c["journal"],c.get("availability","UNKNOWN")) for c in candidates]
    if not rows:
        rows=[row(review.get("journal",""))]
    prefs=normalize_profile({} if profile is None else profile)
    return dict(profile=prefs,review_sha256=digest(review),checked_on=date.today().isoformat(),
                status=ledger or {"state":"UNKNOWN","journal":"","source":""},
                research_status="UNKNOWN",application_evidence="" if prefs["target_institutions"] else "未指定机构，按研究受众比较",schedule="",decision_context="",
                rows=rows)

def bounds(rows):
    values=[r["grade"] for r in rows]
    return [(0,4) if v is None else (v,v) for v in values]

def score(grades,weights):
    # With grades 0..4, F=(2*fit+3*bar)/5, B=(peer+reach)/2 and C=ease.
    f,b,c=weights
    fit,bar,peer,reach,ease=grades
    return (f*(4*fit+6*bar)+b*5*(peer+reach)+c*10*ease) / 40

def fmt(n):
    return str(Decimal(str(n)).quantize(Decimal("1"),rounding=ROUND_HALF_UP))

def check_row(r):
    require(present(r.get("journal")), "期刊全称不能为空")
    require(r["availability"] in MODES and r["gate"] in LIMIT,"收稿或限制状态无效")
    values=[]
    for k in AXES:
        a=r[k]
        g=a["grade"]
        require(g is None or (type(g) is int and 0<=g<=4),f"{k} 只允许 0–4 整数或 null")
        if g is not None:
            require(present(a.get("basis")),f"{k} 已评分却缺依据")
        values.append(a)
    if r["availability"]=="CLOSED" or r["gate"]=="BLOCKED":
        return "排除",{}
    if r["peer"]["grade"]==0 or r["ease"]["grade"]==0:
        return "不可行或需核查可信度",{}
    if r["gate"]=="BREAKTHROUGH" or (r["bar"]["grade"] is not None and r["bar"]["grade"]<2):
        return "仅研究预案",{}
    if r["fit"]["grade"] is not None and r["fit"]["grade"]<2:
        return "范围不足",{}
    if r["fit"]["grade"] is None or r["bar"]["grade"] is None:
        return "先核实门槛",{}
    valid_urls=all(re.match(r"^https?://[^\s/]+\S*$",r.get(k) or "") for k in ("policy_url","comparator_url"))
    if (r["availability"]!="OPEN" or r["gate"]!="CLEAR" or not valid_urls or
        not all(present(r.get(k)) for k in ("risk","metrics","switch_if"))):
        return "先核实",{}
    lo,hi=zip(*bounds(values))
    scores={k:(score(lo,w),score(hi,w)) for k,w in PRESETS.items()}
    return ("可比较" if lo==hi else "缺证据"),scores

def verdict(status,science,ledger):
    state=status["state"]
    require(state in EVENTS and science in {"READY","BLOCKED","UNKNOWN"},"核对实际投稿及研究进度")
    if not ledger and status.get("event_hash"):
        return "以前的投稿登记无法核对，暂停排序",False
    if ledger and (ledger["event_hash"]!=status.get("event_hash") or
                   ledger["state"]!=state or ledger["journal"]!=status.get("journal")):
        return "登记与本次记录冲突，核对后重算",False
    if state in ACTIVE or state=="ACCEPTED":
        require(present(status.get("journal")),"请确认真实期刊")
        if state=="ACCEPTED":
            return "已接收。结束选刊，核对正式通知与可披露状态", False
        if state=="REVISION_REQUESTED":
            return "原刊返修。依编辑来信办理，其他候选仅作预案",False
        return "在途。保留当前投稿，其他候选仅作预案，不重复投递",False
    if state=="UNKNOWN" or not present(status.get("source")):
        return "投稿情况待核。仅作比较，不启动投递",False
    if science!="READY":
        return "先核查研究。评分不能消除学术障碍",False
    return "可比较候选。正式投递仍按原流程核对并取得授权",True

def pretty(pair):
    a,b=pair
    return fmt(a) if a==b else fmt(a)+"–"+fmt(b)

def render(data,review,ledger=None):
    require(data['review_sha256']==digest(review),"评审已变化，请重建同稿比较")
    require(date.fromisoformat(data["checked_on"])<=date.today(),"核查日期不能在未来")
    require(data.get("rows") and all(present(data.get(k)) for k in
           ("application_evidence","schedule","decision_context")),"缺候选、个人证据状态、时间约束或选刊背景")
    sci=data["research_status"]
    require(sci in {"READY","BLOCKED","UNKNOWN"},"无效学术状态")
    original=set()
    if review.get("protocol") in SUPPORTED:
        validate_receipt(review)
        roles=review["reviews"]
        if review.get("protocol")!=PROTOCOL:
            sci="UNKNOWN"
        elif screen_route(review) not in ("PASS","COMPARE_VENUES") or roles["venue"]["editorial_status"]!="PASS" or review["editorial_status"]!="PASS":
            sci="BLOCKED"
        original={canonical(v["journal"]) for v in roles["venue"]["candidates"]}
        if (review["technical_status"]!="VERIFIED" or review["novelty_status"]!="SUPPORTED"
            or review["editorial_status"]!="PASS" or roles["venue"]["editorial_status"]!="PASS"
            or roles["novelty"]["novelty_status"]!="SUPPORTED"
            or any(c["status"]!="VERIFIED" for c in roles["technical"]["claims"])):
            sci="BLOCKED"
    else:
        require(present(review.get("journal")) and present(review.get("decision")), "未识别的回执")
        sci="UNKNOWN"
    status=data["status"]
    rejected={canonical(n) for n in (ledger or {}).get("rejected",[])}
    if status["state"]=="REJECTED":
        rejected.add(canonical(status["journal"]))
    action,may_compare=verdict(status,sci,ledger)
    if status["state"] in ACTIVE | END | {"ACCEPTED"}:
        require(present(status.get("source")) and present(status.get("journal")),"补充真实状态依据与期刊")
    doc=["# 同稿选刊对照",describe_profile(normalize_profile(data.get("profile",{}))),f"核查日期 {data['checked_on']} · 回执 {digest(review)[:16]}",
         f"**{action}**",f"真实记录 {status['state']} · {status.get('journal','')} · {status.get('source','')}",
         f"原模拟决定 {review.get('journal','')} · {review.get('decision','')} · 本轮学术状态 {sci}",
         data["decision_context"],data["application_evidence"],data["schedule"],
         "下表为偏好分，满分 100。分数不能预测录用或招生结果。区间表示缺项的上下限。",
         "| 刊名 | 可比性 | 范围 | 门槛 | 同行 | 读者 | 便利 | 均衡 | 发表优先 | 读者优先 |\n"
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    pool=[]; names=set(); details=[]; table=[]; uncertain=[]
    for r in data["rows"]:
        label,ss=check_row(r)
        name=r["journal"].strip()
        normal=canonical(name)
        require(normal not in names,"同一本刊不能重复参加比较")
        names.add(normal)
        if (review.get("protocol")==PROTOCOL and review["desk"]["decision"]=="HOLD_SCOPE"
                and normal==canonical(review["journal"])):
            label,ss="初筛范围不符",{}
        elif normal in rejected and not present(r.get("resubmit_evidence")):
            label,ss="原刊已拒",{}
        elif normal in rejected:
            details.append("重投依据 · "+name+"　"+r["resubmit_evidence"])
        if label=="可比较":
            pool.append((name,ss))
        elif label=="缺证据":
            uncertain.append((name,ss))
        line=[name.replace("|",r"\|"),label]+[str(r[k]["grade"]) if r[k]["grade"] is not None else "待核" for k in AXES]
        line.extend(pretty(ss[k]) if ss else "—" for k in PRESETS)
        table.append("| "+" | ".join(line)+" |")
        details += ["## "+name, "范围与规则 "+(r.get("policy_url") or "待核"),
                    "可比论文 "+(r.get("comparator_url") or "待核"), r.get("metrics") or "指标待核"]
        details += [f"- {LABELS[k]}　{r[k].get('basis') or '待核'}" for k in AXES]
        details += ["主要风险　"+(r.get("risk") or "待核"),"何时改变判断　"+(r.get("switch_if") or "待核")]
    require(original <= names,"需保留并说明所有原盲评候选的去留")
    doc += ["\n".join(table)]
    if not pool:
        doc += ["没有证据充分的可比对象。补证后再排。"]
    elif may_compare:
        for preset in PRESETS:
            best=max(s[preset][0] for n,s in pool)
            near=[n for n,s in pool if best-s[preset][0]<=5]
            possible=[n for n,s in uncertain if s[preset][1]>=best-5]
            msg=f"{preset}　"+"、".join(near)
            if len(near)>1:
                msg+="（相差不超过 5 分，结合具体风险裁决）"
            if possible:
                msg+="。补证可能改变比较结果的期刊有 "+"、".join(possible)
            doc.append(msg)
        if len(pool)==1:
            doc.append("仅一刊证据齐备，无法判断其他刊是否更优。")
    else:
        doc.append("暂停首投排序。表中分值仅供回顾与条件预案。")
    doc += ["F = 0.4 × 范围 + 0.6 × 门槛，B = (同行 + 读者) / 2，C = 便利。"
            "对 F、B、C 依次取权重 45/40/15、60/25/15、30/55/15，加权和除以 4。"
            "取整只用于展示。研究证据和实际投稿状态优先。"]
    return "\n\n".join(doc+details)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("init","score"))
    for arg in ("review","out","input","project"):
        p.add_argument("--"+arg,type=native_path,required=arg in ("review","out"))
    p.add_argument("--profile",type=native_path,help="Optional private JSON file for init")
    a=p.parse_args()
    require(not a.profile or a.command=="init","score 使用选刊卡片内的设置")
    check_scratch(a.out)
    require(not any(p.name.casefold()=="submission" for p in a.out.resolve().parents),
            "选刊记录须位于投稿包之外")
    review=read_json(a.review)
    project=a.project
    if a.review.parent.name=="records" and re.fullmatch(r"v[1-9]\d*",a.review.parent.parent.name):
        inferred=a.review.parents[2]
        require(not project or project.resolve()==inferred.resolve(), "项目与回执所在项目不一致")
        project=inferred
    ledger=from_ledger(project)
    if a.command=="init":
        content=json_text(seed(review,ledger,read_profile(a.profile or os.getenv("PAPER_PROFILE"))))
    else:
        require(a.input,"score 需要 --input")
        content=render(read_json(a.input),review,ledger)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    write_once(a.out,content)
    print(display_path(a.out))

if __name__=="__main__":
    try:
        main()
    except (OSError,KeyError,TypeError,ValueError) as error:
        raise SystemExit(str(error))
