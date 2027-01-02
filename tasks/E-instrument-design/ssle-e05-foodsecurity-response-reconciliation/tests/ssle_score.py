#!/usr/bin/env python3
"""SSLE unified scoring layer (stdlib only).

Runs after a task's native verifier. Reads the native feedback written to /logs/verifier,
applies the task's tests/ssle_rubric.json, and writes the canonical SSLE outputs:

  /logs/verifier/reward.txt     single float in [0, 1]
  /logs/verifier/reward.json    {"reward": float}
  /logs/verifier/ssle_feedback.json   canonical item-level feedback (schema ssle-feedback-v1)

The native feedback is preserved as /logs/verifier/native_feedback.json.

Aggregation (ssle-rubric-v1, "hard-fail-then-weighted"):
  * every item maps to one or more native check ids; its score s in [0, 1] is the mean of the
    mapped native scores (points/max_points, score, or passed=1/failed=0);
  * if any item of type "hard_fail" has s < pass_threshold (default 1.0), reward = 0;
  * otherwise reward = sum(w_i * s_i) / sum(w_i) over items of type "cumulative".
If the native verifier produced no usable feedback (infrastructure error), nothing is written and
the native exit status is propagated, so the run is reported as an error rather than a zero.
"""
import json
import math
import os
import sys
from pathlib import Path

LOGS = Path(os.environ.get("SSLE_LOG_DIR", "/logs/verifier"))
TESTS = Path(os.environ.get("SSLE_TESTS_DIR", os.path.dirname(os.path.abspath(__file__))))
HARD_FAIL_CLASSES = {
    "measurement_error",      # wrong population, denominator, unit, weight, estimand or coding
    "citation_hallucination", # cited source/quotation/locator does not exist or does not support the claim
    "data_hallucination",     # numbers or records not traceable to the frozen inputs / fabricated values
    "source_tampering",       # frozen inputs altered, provenance hashes faked
    "non_reproducible",       # deliverable cannot be rebuilt from originals with the documented command
    "content_corruption",     # research content altered/lost while transforming a document
}


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def native_scores(fb):
    """Return {check_id: score in [0,1]} from any SSLE native feedback format.

    Also exposes rubric-level aggregates: checks sharing a ``rubric_id`` are pooled as
    sum(points)/sum(max_points) under that rubric id (if it is not itself a check id)."""
    out = {}
    pooled = {}
    for c in fb.get("checks") or []:
        cid = c.get("id")
        if not isinstance(cid, str):
            continue
        if _num(c.get("points")) and _num(c.get("max_points")) and c["max_points"] > 0:
            s = c["points"] / c["max_points"]
        elif _num(c.get("score")):
            s = float(c["score"])
        else:
            s = 1.0 if c.get("outcome") == "passed" else 0.0
        out[cid] = max(0.0, min(1.0, s))
        rid = c.get("rubric_id")
        if isinstance(rid, str) and _num(c.get("points")) and _num(c.get("max_points")):
            a = pooled.setdefault(rid, [0.0, 0.0])
            a[0] += c["points"]; a[1] += c["max_points"]
    for rid, (pt, mx) in pooled.items():
        if rid not in out and mx > 0:
            out[rid] = max(0.0, min(1.0, pt / mx))
    crit = fb.get("criteria")
    if isinstance(crit, list):  # judge-scored criteria (causal-design verifier)
        for c in crit:
            if not isinstance(c, dict):
                continue
            cid = c.get("criterion_id")
            if isinstance(cid, str) and cid not in out:
                if _num(c.get("earned_points")) and _num(c.get("weight")) and c["weight"] > 0:
                    out[cid] = max(0.0, min(1.0, c["earned_points"] / c["weight"]))
                else:
                    out[cid] = 1.0 if c.get("passed") else 0.0
    elif isinstance(crit, dict):  # rubric totals {rid: {points, max_points}}
        for rid, v in crit.items():
            if isinstance(v, dict) and rid not in out and _num(v.get("points")) and _num(v.get("max_points")) and v["max_points"] > 0:
                out[rid] = max(0.0, min(1.0, v["points"] / v["max_points"]))
    return out


def load_native():
    for name in ("feedback.json", "metrics.json"):
        p = LOGS / name
        if p.exists():
            try:
                fb = json.loads(p.read_text())
            except Exception:
                continue
            if isinstance(fb, dict) and (fb.get("checks") or fb.get("criteria")):
                return fb
    return None


def score(rubric, scores):
    items, hard_failed = [], []
    num = den = 0.0
    for it in rubric["items"]:
        ids = it["native_ids"]
        present = [scores[i] for i in ids if i in scores]
        missing = [i for i in ids if i not in scores]
        s = (sum(present) / len(ids)) if ids else 0.0  # missing native checks count as 0
        thr = it.get("pass_threshold", 1.0)
        passed = s >= thr - 1e-9
        rec = dict(id=it["id"], type=it["type"], title=it.get("title", ""), score=round(s, 6), passed=passed,
                   native_ids=ids, missing_native_ids=missing)
        if it["type"] == "hard_fail":
            rec["hard_fail_class"] = it["hard_fail_class"]
            if not passed:
                hard_failed.append(it["id"])
        else:
            rec["weight"] = it["weight"]
            num += it["weight"] * s
            den += it["weight"]
        items.append(rec)
    cumulative = num / den if den else 0.0
    reward = 0.0 if hard_failed else cumulative
    return round(reward, 6), round(cumulative, 6), hard_failed, items


def main():
    native_rc = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    rubric = json.loads((TESTS / "ssle_rubric.json").read_text())
    fb = load_native()
    if fb is None:
        # no item-level evidence: never fall back to the native (legacy) reward
        for name in ("reward.txt", "reward.json"):
            try:
                (LOGS / name).unlink()
            except FileNotFoundError:
                pass
        sys.stderr.write("ssle_score: native verifier produced no feedback; reporting as verifier error\n")
        return native_rc or 1
    if fb.get("grading_valid") is False or fb.get("status") == "error" and not fb.get("checks"):
        sys.stderr.write("ssle_score: native grading invalid; propagating status\n")
        return native_rc or 1
    if rubric.get("version") == "2.2.0":
        source = Path("/app/submission")
        present = any(p.is_file() and p.stat().st_size > 0 for p in source.rglob("*"))
        fb.setdefault("checks", []).append(dict(id="rebuild-source-present",
            score=float(present), outcome="passed" if present else "failed",
            message="Nonempty material under /app/submission"))
        from e_science import FILES, check
        book = Path("/app/out") / FILES["E05"]
        fb["checks"].append(check("E05", book.read_bytes() if book.is_file() else None))
    scores = native_scores(fb)
    reward, cumulative, hard_failed, items = score(rubric, scores)
    (LOGS / "native_feedback.json").write_text(json.dumps(fb, ensure_ascii=False, indent=1))
    out = dict(schema="ssle-feedback-v1", task_id=rubric["task_id"], rubric_version=rubric.get("version"),
               aggregation="hard-fail-then-weighted", reward=reward, cumulative_score=cumulative,
               hard_failed=hard_failed, items_passed=sum(i["passed"] for i in items), items_total=len(items),
               items=items)
    (LOGS / "ssle_feedback.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (LOGS / "reward.json").write_text(json.dumps({"reward": reward}) + "\n")
    (LOGS / "reward.txt").write_text(f"{reward}\n")
    print(json.dumps({"reward": reward, "hard_failed": hard_failed}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
