#!/usr/bin/env python3
"""IT5440 — tính lại toàn bộ bảng số liệu và kiểm định từ log thô.

Chỉ thư viện chuẩn. Chạy từ bất kỳ đâu:
    python3 analysis/analyze.py

Đọc ccbench/results/local_* (model cục bộ) và các lượt Claude đã công bố
(main_haiku, main_sonnet, oracle_trace_*) để so sánh trên cùng 64 câu.
Mọi điểm được chấm lại từ raw_response bằng scorer s2 hiện hành.

Quy ước theo giao thức của paper (Mục III):
- Mẫu số của mọi ô là SỐ MỤC (64), không phải số lượt ok: lượt lỗi
  (status != ok) gán nhãn "không có đáp án" và tính là sai (III-C).
- Bốn nhãn phản hồi: đúng / từ chối / đoán sai / không có đáp án (III-C).
- Điều kiện tham chiếu của S3 là oracle theo vết (oracle_trace) (III-D);
  R(c) = P(đúng dưới c | đúng dưới oracle_trace).
- Họ so sánh chọn lọc so với cắt được hiệu chỉnh Holm (III-F).
- Phân rã Acc = a·u + (1−a)·g với a = đủ đơn vị gold viết tay (III-B, Bảng VI).
- V7: liệt kê ô có > 5% phản hồi chạm trần output và phân tích độ nhạy.

Ghi analysis/output/: SUMMARY.md, summary.json, cells.csv, mcnemar.csv, decomposition.csv.
"""

import csv
import json
import math
import os
import random
import statistics
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ccbench"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from ccbench.runner import load_records  # noqa: E402

RESULTS = os.path.join(ROOT, "ccbench", "results")
OUT = os.path.join(ROOT, "analysis", "output")
Z = 1.959964
REFERENCE = "oracle_trace"          # điều kiện tham chiếu của S3 (paper III-D)
TRUNC_FLAG = 0.05                   # ngưỡng V7 ghi trong RUNPLAN §4.1
LOCAL_PREFIXES = ("local_qwen7b", "local_qwen9b", "local_qwen14b")
CLAUDE_DIRS = {
    "claude-haiku-5-5": ["main_haiku-20261113-184053", "oracle_trace_haiku-20261113-202029"],
    "claude-sonnet-5-5": ["main_sonnet-20261113-184443", "oracle_trace_sonnet-20261113-205901"],
}
REFUSAL_MARKERS = ("unknown", "insufficient", "not enough", "cannot determine", "can't determine",
                   "cannot be determined", "not provided", "not available", "no code")
LABELS = ("correct", "refusal", "wrong_guess", "no_answer")
LABEL_VI = {"correct": "đúng", "refusal": "từ chối", "wrong_guess": "đoán sai", "no_answer": "không đáp án"}


# ---------------------------------------------------------------- thống kê

def wilson(k, n):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
    return min(1.0, 2 * tail)


def holm(pvals):
    """pvals: {key: p} -> {key: p hiệu chỉnh Holm}."""
    keys = sorted(pvals, key=lambda k: pvals[k])
    m = len(keys)
    adj, running = {}, 0.0
    for i, k in enumerate(keys):
        running = max(running, min(1.0, (m - i) * pvals[k]))
        adj[k] = running
    return adj


def bootstrap_diff(xs, ys, seed=7, iters=10000):
    """CI 95% cho mean(x)-mean(y) ghép cặp theo mục (xs, ys: list 0/1 cùng thứ tự)."""
    n = len(xs)
    if n == 0:
        return (0.0, 0.0, 0.0)
    diffs = [x - y for x, y in zip(xs, ys)]
    point = sum(diffs) / n
    rng = random.Random(seed)
    boots = []
    for _ in range(iters):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        boots.append(s / n)
    boots.sort()
    return point, boots[int(0.025 * iters)], boots[int(0.975 * iters)]


# ---------------------------------------------------------------- bản ghi

def cell_key(strategy, budget):
    if budget is None and strategy != "full":
        return strategy
    return "%s@%s" % (strategy, "full" if budget is None else budget)


def is_correct(r):
    return r.get("status") == "ok" and bool((r.get("scores") or {}).get("correct"))


def is_truncated(r):
    return (r.get("provider_extra") or {}).get("done_reason") == "length"


def response_label(r):
    """Bốn nhãn của paper (III-C). Prompt p1 không có tuỳ chọn UNKNOWN, nên 'từ chối'
    được nhận khi answer là null/chuỗi rỗng hoặc khẳng định không đủ thông tin.
    Danh sách rỗng [] KHÔNG tính là từ chối: với câu dạng tập hợp nó là một khẳng định
    cụ thể ("không có phần tử nào"), nên là đoán sai nếu không khớp đáp án."""
    if r.get("status") != "ok":
        return "no_answer"
    s = r.get("scores") or {}
    if s.get("correct"):
        return "correct"
    if s.get("error_class") == "format_error":
        return "no_answer"
    pred = s.get("pred_answer")
    if pred is None or pred == "":
        return "refusal"
    if isinstance(pred, str) and any(m in pred.lower() for m in REFUSAL_MARKERS):
        return "refusal"
    return "wrong_guess"


def gather():
    """-> {model_label: {cell_key: {item_id: rec}}} + metadata toàn cục."""
    models = defaultdict(lambda: defaultdict(dict))
    meta = {"runs": [], "guards": []}
    dirs = sorted(os.listdir(RESULTS)) if os.path.isdir(RESULTS) else []
    for d in dirs:
        path = os.path.join(RESULTS, d)
        if not os.path.isfile(os.path.join(path, "results.jsonl")):
            continue
        is_local = d.startswith(LOCAL_PREFIXES)
        is_claude = any(d in v for v in CLAUDE_DIRS.values())
        if not (is_local or is_claude):
            continue
        recs = load_records(path)
        meta["runs"].append({"dir": d, "n_records": len(recs)})
        for r in recs:
            label = r["model_label"]
            ck = cell_key(r["strategy"], r["budget"])
            prev = models[label][ck].get(r["item_id"])
            if prev is None or r.get("timestamp", "") >= prev.get("timestamp", ""):
                models[label][ck][r["item_id"]] = r
            if is_local and r.get("status") == "ok":
                extra = r.get("provider_extra") or {}
                itok = r.get("input_tokens") or 0
                # Ollama cắt âm thầm khi prompt vượt num_ctx; dấu hiệu là số token thật
                # (prompt_eval_count) chạm sát cửa sổ. context_recall KHÔNG phát hiện được
                # việc này vì nó tính trên prompt ccbench dựng, trước khi gửi đi.
                if itok and itok + (r.get("output_tokens") or 0) >= extra.get("num_ctx", 32768) - 64:
                    meta["guards"].append("context window saturated (possible silent truncation): %s %s %s input=%d"
                                          % (label, ck, r["item_id"], itok))
                if extra.get("thinking_chars", 0) > 0:
                    meta["guards"].append("thinking leaked: %s %s %s" % (label, ck, r["item_id"]))
    return models, meta


def correct_ids(cell):
    return {i for i, r in cell.items() if is_correct(r)}


def cell_stats(cell):
    recs = list(cell.values())
    n = len(recs)                                   # mẫu số = số mục (lỗi tính là sai)
    k = sum(1 for r in recs if is_correct(r))
    acc, lo, hi = wilson(k, n)
    ok = [r for r in recs if r.get("status") == "ok"]
    labels = defaultdict(int)
    for r in recs:
        labels[response_label(r)] += 1
    errs = defaultdict(int)
    for r in ok:
        errs[(r.get("scores") or {}).get("error_class", "?")] += 1
    itoks = [r.get("input_tokens") for r in ok if r.get("input_tokens")]
    otoks = [r.get("output_tokens") for r in ok if r.get("output_tokens") is not None]
    n_trunc = sum(1 for r in ok if is_truncated(r))
    return {
        "n": n, "n_ok": len(ok), "n_error": n - len(ok), "correct": k, "acc": acc, "ci_lo": lo, "ci_hi": hi,
        "n_truncated": n_trunc, "trunc_rate": n_trunc / n if n else 0.0,
        "n_parse_error": sum(1 for r in ok if (r.get("scores") or {}).get("parse_error")),
        "mean_input_tokens": sum(itoks) / len(itoks) if itoks else None,
        "max_input_tokens": max(itoks) if itoks else None,
        "median_output_tokens": statistics.median(otoks) if otoks else None,
        "mean_context_recall": sum((r.get("scores") or {}).get("context_recall", 0) for r in ok) / len(ok) if ok else None,
        "labels": {lb: labels.get(lb, 0) for lb in LABELS},
        "error_classes": dict(errs),
        "acc_by_level": {lv: wilson(sum(1 for r in recs if r["level"] == lv and is_correct(r)),
                                    sum(1 for r in recs if r["level"] == lv))
                         for lv in ("L1", "L2", "L3", "L4", "L5")},
    }


def decompose(cell):
    """Phân rã công thức (1): a = tỉ lệ mục đủ đơn vị gold viết tay (context_recall = 1)."""
    recs = list(cell.values())
    full = [r for r in recs if (r.get("scores") or {}).get("context_recall", 0) >= 1.0]
    part = [r for r in recs if r not in full]
    u = sum(is_correct(r) for r in full) / len(full) if full else None
    g = sum(is_correct(r) for r in part) / len(part) if part else None
    return {"n": len(recs), "a_count": len(full), "a": len(full) / len(recs) if recs else None,
            "u": u, "g": g, "acc": sum(is_correct(r) for r in recs) / len(recs) if recs else None}


def paired_compare(cell_a, cell_b, exclude=frozenset()):
    """McNemar ghép cặp trên các mục chung (lỗi tính là sai), bỏ các mục trong exclude."""
    ids = (set(cell_a) & set(cell_b)) - set(exclude)
    ca, cb = correct_ids(cell_a) & ids, correct_ids(cell_b) & ids
    b, c = len(ca - cb), len(cb - ca)
    n = len(ids)
    diff = (len(ca) - len(cb)) / n if n else 0.0
    return {"n": n, "diff_pp": round(diff * 100, 1), "a_only": b, "b_only": c, "p": mcnemar_exact(b, c)}


def size_of(label):
    return int("".join(ch for ch in label.split("-")[-1] if ch.isdigit()) or 0)


# ---------------------------------------------------------------- main

def main():
    os.makedirs(OUT, exist_ok=True)
    models, meta = gather()
    local_labels = [l for l in models if not l.startswith("claude")]
    if not local_labels:
        print("Chưa có kết quả cục bộ trong ccbench/results/local_* — chạy trên server trước (SERVER_SETUP.md).")
        return
    order = sorted(models, key=lambda l: (l.startswith("claude"), l))

    cells = {l: {ck: cell_stats(c) for ck, c in models[l].items()} for l in models}

    # ---- R so với điều kiện tham chiếu oracle_trace (paper III-D) ----
    retention = {}
    for l in models:
        ref = correct_ids(models[l].get(REFERENCE, {}))
        retention[l] = {ck: ({"R": len(correct_ids(c) & ref) / len(ref), "kept": len(correct_ids(c) & ref),
                              "ref": len(ref)} if ref else None)
                        for ck, c in models[l].items()}

    # ---- phân rã a/u/g cho BM25 và DGC (Bảng VI của paper) ----
    decomposition = {l: {ck: decompose(models[l][ck]) for ck in sorted(models[l])
                         if ck.split("@")[0] in ("bm25", "dgc", "bm25_namegraph", "full", "fixed")}
                     for l in order}

    # ---- McNemar từng ô giữa các cặp model ----
    pairs = []
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            for ck in sorted(set(models[a]) & set(models[b])):
                pc = paired_compare(models[a][ck], models[b][ck])
                pairs.append({"model_a": a, "model_b": b, "cell": ck, "a_only": pc["a_only"],
                              "b_only": pc["b_only"], "p": pc["p"]})

    # ---- V7: ô vượt ngưỡng cắt output ----
    trunc_flags = {l: {ck: {"n_truncated": s["n_truncated"], "n": s["n"], "rate": round(s["trunc_rate"], 4)}
                       for ck, s in sorted(cells[l].items()) if s["trunc_rate"] > TRUNC_FLAG}
                   for l in local_labels}

    # ---- kiểm định theo RUNPLAN (nhãn: GT = ghi trước, TD = thăm dò, PH = post hoc) ----
    verdicts = {"HL1": {}, "HL2": {}, "HL3": {}, "HL3_trace_PH": {}, "HL4": {}, "HL5": {}, "V7_sensitivity": {}}
    for l in local_labels:
        st = cells[l].get("full@full")
        if st and st["n"]:
            v = "không kết luận"
            if st["acc"] <= 0.85 and st["ci_hi"] < 0.95:
                v = "đạt ngưỡng 'u thấp khi a=1' (acc ≤ 85% và cận trên CI < 95%)"
            elif st["acc"] >= 0.95:
                v = "không đạt (acc ≥ 95%)"
            verdicts["HL1"][l] = {"acc": st["acc"], "ci": [st["ci_lo"], st["ci_hi"]], "verdict": v}

        # HL2 (GT): họ {4K, 8K} của mỗi model, Holm; thêm 2K/16K là thăm dò
        raw = {}
        for bud in (2000, 4000, 8000, 16000):
            ka, kb = "bm25@%d" % bud, "full@%d" % bud
            if ka in models[l] and kb in models[l]:
                raw[bud] = paired_compare(models[l][ka], models[l][kb])
        prereg = {b: raw[b]["p"] for b in (4000, 8000) if b in raw}
        adj = holm(prereg)
        verdicts["HL2"][l] = {}
        for bud, pc in raw.items():
            entry = dict(pc, label="GT" if bud in prereg else "TD")
            if bud in adj:
                entry["p_holm"] = adj[bud]
                if pc["diff_pp"] >= 10 and adj[bud] < 0.05:
                    entry["verdict"] = "tái lập (đạt sau Holm)"
                elif pc["diff_pp"] < 0 and adj[bud] < 0.05:
                    entry["verdict"] = "không tái lập (cắt thắng có ý nghĩa)"
                elif pc["diff_pp"] >= 10 and pc["p"] < 0.05:
                    entry["verdict"] = "đạt ngưỡng chưa hiệu chỉnh, không đạt sau Holm"
                else:
                    entry["verdict"] = "không đạt"
            verdicts["HL2"][l][str(bud)] = entry

        # HL3 (GT): oracle − cả repo; PH: oracle_trace − cả repo (tham chiếu của paper)
        for key, ref_ck in (("HL3", "oracle"), ("HL3_trace_PH", REFERENCE)):
            o, f = models[l].get(ref_ck, {}), models[l].get("full@full", {})
            ids = sorted(set(o) & set(f))
            if ids:
                xs = [1 if is_correct(o[i]) else 0 for i in ids]
                ys = [1 if is_correct(f[i]) else 0 for i in ids]
                pt, lo, hi = bootstrap_diff(xs, ys)
                verdicts[key][l] = {"reference": ref_ck, "ref_minus_full_pp": round(pt * 100, 1),
                                    "ci_pp": [round(lo * 100, 1), round(hi * 100, 1)], "n": len(ids)}

        st = cells[l].get("full@full")
        if st and st["n"]:
            n = st["n"]
            verdicts["HL5"][l] = {
                "labels": {LABEL_VI[k]: v for k, v in st["labels"].items()},
                "use_failure": st["error_classes"].get("use_failure", 0) / n,
                "distractor_confusion": st["error_classes"].get("distractor_confusion", 0) / n,
                "missing_evidence": st["error_classes"].get("missing_evidence", 0) / n}

        # V7: độ nhạy — bỏ các mục bị cắt ở một trong hai ô rồi so lại
        sens = {}
        for name, (ka, kb) in {"oracle_trace_vs_oracle": (REFERENCE, "oracle"),
                               "bm25_vs_full@4000": ("bm25@4000", "full@4000"),
                               "bm25_vs_full@8000": ("bm25@8000", "full@8000"),
                               "oracle_trace_vs_full@full": (REFERENCE, "full@full")}.items():
            ca, cb = models[l].get(ka, {}), models[l].get(kb, {})
            excl = {i for i in set(ca) | set(cb) if (i in ca and is_truncated(ca[i])) or (i in cb and is_truncated(cb[i]))}
            if excl:
                sens[name] = {"excluded": len(excl), "all": paired_compare(ca, cb), "without_truncated": paired_compare(ca, cb, excl)}
        if sens:
            verdicts["V7_sensitivity"][l] = sens

    if len(local_labels) >= 2:
        sizes = sorted(local_labels, key=size_of)
        a, b = sizes[0], sizes[-1]
        wins = losses = ties = 0
        for ck in set(models[a]) & set(models[b]):
            pc = paired_compare(models[b][ck], models[a][ck])     # cùng tập mục, cùng mẫu số
            if pc["a_only"] > pc["b_only"]:
                wins += 1
            elif pc["b_only"] > pc["a_only"]:
                losses += 1
            else:
                ties += 1
        verdicts["HL4"] = {"note": "khác họ (Qwen2.5-Coder vs qwen3.5): khác biệt gộp họ + kích thước, không tách được quy mô",
                           "model_a": a, "model_b": b, "b_wins": wins, "a_wins": losses, "ties": ties}

    answer_mode = {l: {"median_output_tokens_all": statistics.median(
        [r.get("output_tokens") for c in models[l].values() for r in c.values()
         if r.get("status") == "ok" and r.get("output_tokens") is not None] or [0])} for l in local_labels}

    # ---- ghi file ----
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump({"conventions": {"denominator": "số mục; lỗi tính là sai", "reference": REFERENCE,
                                   "trunc_flag": TRUNC_FLAG},
                   "cells": cells, "retention_vs_reference": retention, "decomposition": decomposition,
                   "verdicts": verdicts, "truncation_flags_V7": trunc_flags, "answer_mode": answer_mode,
                   "guards": meta["guards"], "runs": meta["runs"]}, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(OUT, "cells.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "cell", "n", "n_error", "correct", "acc", "ci_lo", "ci_hi",
                    "n_correct", "n_refusal", "n_wrong_guess", "n_no_answer",
                    "n_truncated", "n_parse_error", "mean_input_tokens", "median_output_tokens",
                    "mean_context_recall", "R_vs_oracle_trace"])
        for l in order:
            for ck in sorted(cells[l]):
                s = cells[l][ck]
                rt = retention[l][ck]
                w.writerow([l, ck, s["n"], s["n_error"], s["correct"],
                            "%.4f" % s["acc"], "%.4f" % s["ci_lo"], "%.4f" % s["ci_hi"],
                            *[s["labels"][lb] for lb in LABELS],
                            s["n_truncated"], s["n_parse_error"],
                            "%.0f" % s["mean_input_tokens"] if s["mean_input_tokens"] else "",
                            s["median_output_tokens"] if s["median_output_tokens"] is not None else "",
                            "%.3f" % s["mean_context_recall"] if s["mean_context_recall"] is not None else "",
                            "%.3f" % rt["R"] if rt else ""])
    with open(os.path.join(OUT, "mcnemar.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model_a", "model_b", "cell", "a_only_correct", "b_only_correct", "p_exact"])
        for p in pairs:
            w.writerow([p["model_a"], p["model_b"], p["cell"], p["a_only"], p["b_only"], "%.4f" % p["p"]])
    with open(os.path.join(OUT, "decomposition.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "cell", "n", "a_count", "a", "u", "g", "acc"])
        for l in order:
            for ck, d in decomposition[l].items():
                w.writerow([l, ck, d["n"], d["a_count"], "%.3f" % d["a"],
                            "%.3f" % d["u"] if d["u"] is not None else "",
                            "%.3f" % d["g"] if d["g"] is not None else "", "%.3f" % d["acc"]])

    # ---- SUMMARY.md ----
    def pct(x):
        return "—" if x is None else "%.0f" % (x * 100)

    L = []
    L.append("# SUMMARY — tính từ log thô (analysis/analyze.py)\n")
    L.append("Điểm chấm lại bằng scorer s2 từ raw_response. Mẫu số = số mục (64); lượt lỗi gán "
             "\"không đáp án\" và tính là sai (paper III-C). CI Wilson 95%. "
             "R = tỉ lệ giữ lại so với **oracle theo vết** (điều kiện tham chiếu S3, paper III-D). "
             "Nhãn: Đ = đúng, TC = từ chối, ĐS = đoán sai, KĐ = không đáp án. "
             "Cột `cắt` = số phản hồi chạm trần output (V7).\n")
    for l in order:
        L.append("\n## %s\n" % l)
        L.append("| Ô | n | Đúng | Acc [CI 95%] | R | Đ/TC/ĐS/KĐ | Cắt | Token vào TB | Token ra (trung vị) |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for ck in sorted(cells[l]):
            s = cells[l][ck]
            rt = retention[l][ck]
            lb = s["labels"]
            L.append("| %s | %d | %d | %.1f%% [%.1f–%.1f] | %s | %d/%d/%d/%d | %d | %s | %s |" % (
                ck, s["n"], s["correct"], s["acc"] * 100, s["ci_lo"] * 100, s["ci_hi"] * 100,
                "%.0f%% (%d/%d)" % (rt["R"] * 100, rt["kept"], rt["ref"]) if rt else "—",
                lb["correct"], lb["refusal"], lb["wrong_guess"], lb["no_answer"],
                s["n_truncated"],
                "%.0f" % s["mean_input_tokens"] if s["mean_input_tokens"] else "—",
                "%.0f" % s["median_output_tokens"] if s["median_output_tokens"] is not None else "—"))

    L.append("\n## Phân rã Acc = a·u + (1−a)·g (gold viết tay, như Bảng VI của paper)\n")
    L.append("| Model | Ô | a (mục) | u % | g % | Acc % |")
    L.append("|---|---|---|---|---|---|")
    for l in order:
        for ck, d in decomposition[l].items():
            if ck.split("@")[0] in ("bm25", "dgc"):
                L.append("| %s | %s | %d/%d | %s | %s | %s |" % (l, ck, d["a_count"], d["n"], pct(d["u"]), pct(d["g"]), pct(d["acc"])))

    L.append("\n## V7 — ô có > %d%% phản hồi chạm trần output\n" % round(TRUNC_FLAG * 100))
    any_flag = False
    for l, fl in trunc_flags.items():
        for ck, f in fl.items():
            any_flag = True
            L.append("- %s · %s: %d/%d (%.1f%%)" % (l, ck, f["n_truncated"], f["n"], f["rate"] * 100))
    if not any_flag:
        L.append("Không ô nào vượt ngưỡng.")

    L.append("\n## Kiểm định theo RUNPLAN\n")
    L.append("```json\n%s\n```" % json.dumps(verdicts, indent=2, ensure_ascii=False))
    L.append("\n## Chế độ trả lời\n")
    L.append("Prompt p1 yêu cầu JSON trực tiếp (giải thích ≤ 2 câu), không suy luận từng bước. "
             "Trung vị token ra toàn lưới: " + ", ".join("%s %.0f" % (l, v["median_output_tokens_all"])
                                                        for l, v in answer_mode.items()) + ".")
    L.append("\n## Cảnh báo nhiễu (guards)\n")
    if meta["guards"]:
        L.extend("- " + g for g in meta["guards"][:50])
        L.append("\nTổng: %d cảnh báo." % len(meta["guards"]))
    else:
        L.append("Không có cảnh báo nào (không prompt nào chạm sát cửa sổ num_ctx, không rò thinking). "
                 "Token thật lớn nhất ở ô cả-repo: " + ", ".join(
                     "%s %d" % (l, cells[l]["full@full"]["max_input_tokens"]) for l in local_labels
                     if cells[l].get("full@full") and cells[l]["full@full"]["max_input_tokens"]) + " / 32.768.")
    L.append("\n## Các lượt đã đọc\n")
    L.extend("- %s (%d bản ghi)" % (r["dir"], r["n_records"]) for r in meta["runs"])
    with open(os.path.join(OUT, "SUMMARY.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("đã ghi:", OUT)
    print("models:", ", ".join(order))
    if meta["guards"]:
        print("CẢNH BÁO: %d guard flags — xem SUMMARY.md" % len(meta["guards"]))


if __name__ == "__main__":
    main()
