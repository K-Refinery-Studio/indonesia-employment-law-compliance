#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline lexical lookup for the Indonesian employment-law knowledge package.

Only Python 3 standard library is used. It is a deterministic baseline retriever,
not an answer generator: the calling skill/LLM must answer only from returned units.
"""
import argparse
import io
import json
import math
import os
import re
import sys
import unicodedata

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS_PATH = os.path.join(ROOT, "knowledge", "units.jsonl")
GAPS_PATH = os.path.join(ROOT, "gaps", "gaps.jsonl")


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[\s\u3000]+", "", s)


def tokenize(s):
    """CJK character n-grams (2/3) plus ASCII words/numbers; no external segmenter."""
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    out = set()
    for run in re.findall(r"[\u3400-\u9fff]+", s):
        if len(run) == 1:
            out.add(run)
        for n in (2, 3):
            for i in range(len(run) - n + 1):
                out.add(run[i:i + n])
    compact = s.replace(" ", "")
    for w in re.findall(r"[a-z0-9][a-z0-9./%-]*", compact):
        if len(w) >= 2:
            out.add(w)
        # also break alphanumeric mixes such as pph21 -> pph, 21
        for p in re.findall(r"[a-z]+|\d+", w):
            if len(p) >= 2:
                out.add(p)
    return out


def load_jsonl(path):
    rows = []
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


UNITS = load_jsonl(UNITS_PATH)
GAPS = load_jsonl(GAPS_PATH) if os.path.isfile(GAPS_PATH) else []


def docs_for(u):
    return {
        "title": (u.get("title") or "") + " " + " ".join(u.get("aliases") or []),
        "question": " ".join(u.get("question") or []),
        "trigger": u.get("trigger") or "",
        "key_points": " ".join(u.get("key_points") or []),
        "body": u.get("body") or "",
        "topic": (u.get("topic") or "") + " " + (u.get("type") or ""),
    }


DOCS = [(u, docs_for(u), {k: tokenize(v) for k, v in docs_for(u).items()}) for u in UNITS]
FIELD_WEIGHT = {"title": 5.0, "question": 4.2, "trigger": 1.6, "key_points": 2.0, "body": 1.0, "topic": 0.35}


def idf_table():
    df = {}
    for _, _, fields in DOCS:
        allterms = set()
        for t in fields.values():
            allterms |= t
        for t in allterms:
            df[t] = df.get(t, 0) + 1
    n = max(1, len(DOCS))
    return {t: math.log((n + 1.0) / (c + 0.5)) + 0.1 for t, c in df.items()}


IDF = idf_table()


def search(query, top_k=5, topic=None, min_score=0.0):
    q = tokenize(query)
    if not q:
        return []
    scored = []
    for u, docs, fields in DOCS:
        if topic and topic.lower() not in (u.get("topic") or "").lower():
            continue
        score = 0.0
        for fname, terms in fields.items():
            hit = q & terms
            if hit:
                score += FIELD_WEIGHT[fname] * sum(IDF.get(t, 0.1) for t in hit)
        # exact substring boosts (ignore whitespace)
        nq = norm(query)
        if len(nq) >= 3:
            for fname, w in (("title", 1.5), ("question", 1.2), ("body", 0.3)):
                if nq in norm(docs[fname]):
                    score += w
        if score > min_score:
            scored.append((score, u))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return scored[:max(1, top_k)]


def gap_is_asked(need_id, qn):
    """Conservative intent rules for unresolved need domains; qn is NFKC-lowercase compact."""
    def has(*words):
        return any(w in qn for w in words)
    if need_id == "P1-27":
        return has("pph", "pph21", "个税", "个人所得税", "所得税", "pajakpenghasilan")
    if need_id == "P1-16":
        return has("最低工资", "upahminimum", "ump", "umk", "umsp", "umr") and has(
            "多少", "是多少", "数额", "金额", "印尼盾", "现在", "现行", "今年", "明年", "标准", "调整", "雅加达", "泗水", "万隆", "勿加泗")
    if need_id == "P1-19":
        return has("bpjs", "社保", "社会保障", "医保", "jkn", "kesehatan", "ketenagakerjaan") and has(
            "登记", "参保", "增员", "减员", "增减员", "申报", "申领", "报销", "经办", "流程", "材料", "怎么办理", "如何办理")
    if need_id in ("P1-29", "P2-21"):
        return has("案例", "判例", "判决", "真实例子", "真实事件", "实例", "以案") and has(
            "解除", "辞退", "解雇", "劳动", "用工", "争议", "纠纷", "罢工", "处罚", "违规")
    if need_id in ("P1-30", "P2-23"):
        return has("视角", "立场", "不同看法", "三方", "各方观点") and has("雇主", "员工", "工会", "监察", "解除", "争议", "纪律")
    if need_id == "P2-15":
        return has("调解", "仲裁", "劳动法院", "工业关系法院", "仲裁庭", "诉讼", "争议处理") and has(
            "期限", "时限", "多少天", "多少日", "多久", "阶段", "流程", "几天", "几日")
    if need_id == "P2-20":
        return has("证据", "核验", "清单", "核对表", "检查表") and has("解除", "辞退", "解雇", "违纪", "旷工")
    if need_id == "P1-28":
        return has("立法目的", "为什么印尼", "为什么劳动法", "因果关系", "风险后果") and has("用工", "劳动法", "日常", "hr")
    return False


def gap_matches(query, top_k=3):
    qn = norm(query)
    out = []
    for g in GAPS:
        if not gap_is_asked(g["need_id"], qn):
            continue
        score = sum(1.0 for h in ("pph", "个税", "所得税", "最低工资", "社保", "bpjs", "争议", "解除", "案例", "判例", "视角", "立场", "因果", "立法目的") if h in qn)
        out.append((score, g))
    out.sort(key=lambda x: (-x[0], x[1]["need_id"]))
    return [dict(score=round(s, 3), need_id=g["need_id"], topic=g["topic"], reason=g["reason"],
                 need_text=g["need_text"], runtime_guidance=g["runtime_guidance"], authoritative_gap=True) for s, g in out[:top_k]]


def print_unit(u, score=None, full=False):
    if score is not None:
        print("score=%.2f  %s  [%s | 置信度%s | 复核%s]" % (score, u["id"], u["topic"], u["confidence"], u["next_review_at"]))
    print("标题：" + u["title"])
    if full:
        print("问法：" + " / ".join(u["question"]))
        print("别名：" + " / ".join(u["aliases"]))
        print("触发：" + u["trigger"])
        print("适用：" + u["scope"]["applies_to"])
        print("排除：" + u["scope"]["excludes"])
        print("\n" + u["body"] + "\n")
        print("要点：")
        for k in u["key_points"]:
            print(" - " + k)
        if u["criteria"]:
            print("判断标准：")
            for k in u["criteria"]:
                print(" - " + k)
        if u["open_questions"]:
            print("注意事项/开放问题：")
            for k in u["open_questions"]:
                print(" - " + k)
    else:
        print("[%s|%s|%s] %s" % (u["id"], u["type"], u["confidence"], u["title"]))


def main(argv=None):
    p = argparse.ArgumentParser(description="离线检索印尼用工法律法规知识库单元（仅词面基线，不生成答案）")
    p.add_argument("query", nargs="?", help="员工/HR 的自然语言问题或关键词")
    p.add_argument("--top", type=int, default=5, help="返回前几条，默认5")
    p.add_argument("--topic", help="按知识领域子串过滤，例如 工时 或 外籍")
    p.add_argument("--id", dest="uid", help="按单元编号精确读取，例如 KU-0009")
    p.add_argument("--gaps", action="store_true", help="列出全部已登记缺口（没有已确认答案的问题领域）")
    p.add_argument("--stats", action="store_true", help="输出包统计")
    p.add_argument("--json", action="store_true", help="JSON 输出，推荐供 skill 调用")
    p.add_argument("--full", action="store_true", help="文本输出时打印命中单元的完整内容")
    args = p.parse_args(argv)
    if args.stats:
        import collections
        st = {"units": len(UNITS), "by_confidence": dict(collections.Counter(u["confidence"] for u in UNITS)),
              "by_type": dict(collections.Counter(u["type"] for u in UNITS)), "gaps": len(GAPS)}
        print(json.dumps(st, ensure_ascii=False, indent=2) if args.json else st)
        return 0
    if args.gaps:
        if args.json:
            print(json.dumps({"gaps": GAPS}, ensure_ascii=False, indent=2))
        else:
            for g in GAPS:
                print("%s [%s] %s" % (g["need_id"], g["reason"], g["need_text"]))
        return 0
    if args.uid:
        hit = next((u for u in UNITS if u["id"].lower() == args.uid.lower()), None)
        if not hit:
            print("未找到单元：" + args.uid, file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(hit, ensure_ascii=False, indent=2))
        else:
            print_unit(hit, full=True)
        return 0
    if not args.query or not args.query.strip():
        p.print_help()
        return 2
    hits = search(args.query, top_k=args.top, topic=args.topic)
    gaps = gap_matches(args.query)
    if args.json:
        obj = {"query": args.query, "retriever": "offline-lexical-baseline-v1",
               "matches": [dict(score=round(s, 3), **u) for s, u in hits],
               "gap_warnings": gaps,
               "answer_policy": "只能依据 matches 中单元的 body/key_points/scope/criteria 作答并标注编号；confidence 非高或 open_questions 非空时必须提示；无可靠命中或命中缺口时如实说明知识库没有找到，不编造；不替代律师意见。"}
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        if not hits:
            print("知识库未找到相关单元。请如实告知没有找到依据，不要猜测。")
        for s, u in hits:
            print_unit(u, score=s, full=args.full)
            print()
        if gaps:
            print("【登记缺口提示】以下问题没有已确认知识单元，应如实说明没有找到：")
            for g in gaps:
                print(" - %s %s" % (g["need_id"], g["need_text"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
