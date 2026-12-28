#!/usr/bin/env python3
"""Acceptance score aggregator for lean-design-system (ACCEPTANCE.md 2026-12-27).

Reads archived raw judge scores (JSON or CSV), computes means, paired
differences (plugin - baseline, paired by judge x task), 95% confidence
intervals (Student t), and the section-A verdict. Optionally checks
section-B efficiency from an automatic cost tally JSON.

Raw score formats
  JSON: {"scores": [{"judge": "j1", "task": "H1", "page": "plugin",
                      "items": [4,4,5,4,4,5,5,4]}, ...]}
        ("total": 35 may replace "items")
  CSV : header judge,task,page,total   (or judge,task,page,i1,...,i8)

Section B requires matching nonempty run_id fields in both JSON objects
(or a run_id column in every CSV score row). Costs alone are diagnostic.
All counters are required nonnegative integers.

Cost tally format (--costs)
  JSON: {"run_id": "...", "costs": [{"task": "H1", "build": "plugin"|"baseline",
                     "skill_tokens": N, "command_output_tokens": N,
                     "file_read_tokens": N, "screenshot_tokens": N,
                     "output_tokens": N, "commands": N,
                     "iterations": N}, ...]}

Exit codes: 0 = pass, 1 = fail / not established, 2 = input error.
"""
import argparse
import csv
import io
import json
import math
import statistics
import sys

# Two-sided 95% Student t critical values by degrees of freedom.
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
       7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
       13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101,
       19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064,
       25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042}


def mean_ci(values):
    """Return (mean, lo, hi) 95% CI; lo/hi None when n < 2."""
    n = len(values)
    m = statistics.fmean(values)
    if n < 2:
        return m, None, None
    sd = statistics.stdev(values)
    if sd == 0:
        return m, m, m
    t = T95.get(n - 1, 1.96)
    half = t * sd / math.sqrt(n)
    return m, m - half, m + half


def load_scores(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    rows = []
    if path.endswith(".csv"):
        for r in csv.DictReader(io.StringIO(text)):
            items = [float(r[k]) for k in sorted(r) if k.startswith("i")
                     and k[1:].isdigit() and r[k] not in (None, "")]
            if not items and r.get("total") in (None, ""):
                raise ValueError("missing total or rubric")
            total = float(r["total"]) if r.get("total") else sum(items)
            rows.append({"run_id": r.get("run_id"), "judge": r["judge"], "task": r["task"],
                         "page": r["page"], "total": total, "items": items})
    else:
        document = json.loads(text)
        for r in document["scores"]:
            items = [float(x) for x in r.get("items", [])]
            if not items and r.get("total") in (None, ""):
                raise ValueError("missing total or rubric")
            total = float(r["total"]) if "total" in r else sum(items)
            rows.append({"run_id": document.get("run_id"),
                         "judge": r["judge"], "task": r["task"],
                         "page": str(r["page"]), "total": total,
                         "items": items})
    if not rows:
        raise ValueError("no scores found")
    for r in rows:
        if not all(isinstance(r[k], str) and r[k].strip() for k in ("judge", "task")):
            raise ValueError("judge and task must be nonempty strings")
        if not 0 <= r["total"] <= 40 or (r["items"] and (
                len(r["items"]) != 8 or any(not 0 <= x <= 5 for x in r["items"]))):
            raise ValueError("invalid score or rubric items")
        if r["page"] not in ("plugin", "baseline"):
            raise ValueError(f"page must be plugin|baseline: {r}")
        if r["items"] and abs(sum(r["items"]) - r["total"]) > 1e-9:
            raise ValueError(f"items do not sum to total: {r}")
    keys = [(r["judge"], r["task"], r["page"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate judge/task/page rows")
    return rows


def judge_beauty(rows, floor=30.0, min_judges=3, min_tasks=3):
    judges = sorted({r["judge"] for r in rows})
    tasks = sorted({r["task"] for r in rows})
    by = {(r["judge"], r["task"], r["page"]): r["total"] for r in rows}
    missing = [(j, t, p) for j in judges for t in tasks
               for p in ("plugin", "baseline") if (j, t, p) not in by]
    if missing:
        raise ValueError(f"incomplete matrix, missing: {missing}")
    lines, reasons = [], []
    plugin = [by[(j, t, "plugin")] for j in judges for t in tasks]
    baseline = [by[(j, t, "baseline")] for j in judges for t in tasks]
    diffs = [by[(j, t, "plugin")] - by[(j, t, "baseline")]
             for j in judges for t in tasks]
    pm, bm = statistics.fmean(plugin), statistics.fmean(baseline)
    dm, lo, hi = mean_ci(diffs)
    lines.append(f"judges={len(judges)} tasks={len(tasks)} "
                 f"pairs={len(diffs)}")
    lines.append(f"plugin mean   {pm:.2f}")
    lines.append(f"baseline mean {bm:.2f}")
    lines.append(f"paired diff   {dm:+.2f}  95% CI [{lo:+.2f}, {hi:+.2f}]"
                 if lo is not None else f"paired diff {dm:+.2f} (no CI)")
    veto = False
    for t in tasks:
        td = [by[(j, t, "plugin")] - by[(j, t, "baseline")] for j in judges]
        tm, tlo, thi = mean_ci(td)
        tp = statistics.fmean([by[(j, t, "plugin")] for j in judges])
        tb = statistics.fmean([by[(j, t, "baseline")] for j in judges])
        ci = f"[{tlo:+.2f}, {thi:+.2f}]" if tlo is not None else "n/a"
        lines.append(f"  {t}: plugin {tp:.2f} baseline {tb:.2f} "
                     f"diff {tm:+.2f} 95% CI {ci}")
        if thi is not None and thi < 0:
            veto = True
            reasons.append(f"task {t} significantly negative (veto)")
    if len(judges) < min_judges:
        reasons.append(f"only {len(judges)} judges (< {min_judges})")
    if len(tasks) < min_tasks:
        reasons.append(f"only {len(tasks)} tasks (< {min_tasks})")
    if pm < floor:
        reasons.append(f"plugin mean {pm:.2f} below floor {floor}")
    if lo is None or lo <= 0:
        reasons.append("paired difference not significantly positive "
                       "(95% CI not entirely above 0) -> not established")
    passed = not reasons and not veto
    lines.append("A VERDICT: " + ("PASS" if passed else "NOT PASS"))
    lines += [f"  - {r}" for r in reasons]
    return passed, lines


OVERHEAD = ("skill_tokens", "command_output_tokens", "file_read_tokens",
            "screenshot_tokens")
COUNTERS = OVERHEAD + ("output_tokens", "commands", "iterations")


def judge_costs(costs, scores=None, run_id=None, *, floor=30):
    if not isinstance(costs, list) or not costs:
        raise ValueError("costs must be a nonempty list")
    lines, reasons, by = [], [], {}
    for row in costs:
        if not isinstance(row, dict):
            raise ValueError("invalid cost row")
        task, build = row["task"], row["build"]
        if not isinstance(task, str) or not task.strip() or build not in ("plugin", "baseline"):
            raise ValueError("invalid cost task or build")
        if (task, build) in by:
            raise ValueError(f"duplicate costs for {task} {build}")
        for field in COUNTERS:
            if type(row.get(field)) is not int or row[field] < 0:
                raise ValueError(f"{task} {build}: invalid or missing {field}")
        if not row["output_tokens"] or (build == "plugin" and not row["skill_tokens"]):
            raise ValueError(f"{task} {build}: missing build or skill usage")
        by[task, build] = row
    tasks = {task for task, _ in by}
    if scores is None:
        reasons.append("section A not established for this run")
    else:
        if tasks != {row["task"] for row in scores}:
            raise ValueError("cost and score task sets differ")
        if (not isinstance(run_id, str) or not run_id.strip()
                or any(row.get("run_id") != run_id for row in scores)):
            raise ValueError("scores and costs need the same run_id")
        if not judge_beauty(scores, floor=floor)[0]:
            reasons.append("section A did not pass for this run")

    def overhead(c):
        return sum(c[k] for k in OVERHEAD)

    def total(c):
        return overhead(c) + c["output_tokens"]

    for task in sorted(tasks):
        p, b = by.get((task, "plugin")), by.get((task, "baseline"))
        if not p or not b:
            raise ValueError(f"task {task}: need plugin and baseline costs")
        lines.append(f"  {task}: plugin total {total(p)} "
                     f"(overhead {overhead(p)}), baseline total "
                     f"{total(b)}, commands {p.get('commands')}, "
                     f"iterations {p.get('iterations')}")
        if overhead(p) > 12000:
            reasons.append(f"{task}: overhead {overhead(p)} > 12000 (veto)")
        elif overhead(p) > 6000:
            reasons.append(f"{task}: overhead {overhead(p)} > 6000")
        if 5 * total(p) > 9 * total(b):
            reasons.append(f"{task}: plugin total > 1.8x baseline")
        if p["commands"] > 6:
            reasons.append(f"{task}: commands {p['commands']} > 6")
        if p["iterations"] > 2:
            reasons.append(f"{task}: iterations {p['iterations']} > 2")
    lines.append("B VERDICT: " + ("PASS" if not reasons else "NOT PASS"))
    lines += [f"  - {r}" for r in reasons]
    return not reasons, lines


EXAMPLE = {"scores": [
    {"judge": j, "task": t, "page": p, "total": v}
    for j, vals in {"j1": [35, 30, 34, 29, 36, 31],
                    "j2": [34, 31, 35, 30, 35, 30],
                    "j3": [36, 29, 33, 28, 34, 32]}.items()
    for t, p, v in zip(["H1", "H1", "H2", "H2", "H3", "H3"],
                       ["plugin", "baseline"] * 3, vals)]}
# Diffs: 5,5,5 / 3,5,5 / 5,5,2 -> mean 4.67, clearly significant.
NOISY = {"scores": [
    {"judge": j, "task": t, "page": p, "total": v}
    for j, vals in {"j1": [35, 31, 34, 33, 33, 31],
                    "j2": [33, 33, 35, 29, 31, 33],
                    "j3": [34, 29, 32, 33, 35, 25]}.items()
    for t, p, v in zip(["H1", "H1", "H2", "H2", "H3", "H3"],
                       ["plugin", "baseline"] * 3, vals)]}
# Same-baseline noise like 2026-12-26: positive mean, CI straddles 0.


def selftest():
    ok = True
    for name, data, want in [("clear-win", EXAMPLE, True),
                             ("noisy", NOISY, False)]:
        rows = [{"judge": r["judge"], "task": r["task"], "page": r["page"],
                 "total": float(r["total"]), "items": []}
                for r in data["scores"]]
        passed, lines = judge_beauty(rows)
        print(f"[{name}] expect pass={want}")
        print("\n".join(lines))
        ok &= passed == want
    costs = [{"task": "H1", "build": "plugin", "skill_tokens": 3000,
              "command_output_tokens": 900, "file_read_tokens": 400,
              "screenshot_tokens": 800, "output_tokens": 6000,
              "commands": 5, "iterations": 2},
             {"task": "H1", "build": "baseline", "skill_tokens": 0,
              "command_output_tokens": 0, "file_read_tokens": 0,
              "screenshot_tokens": 800, "output_tokens": 7000,
              "commands": 0, "iterations": 1}]
    scores = [dict(r, run_id="demo") for r in EXAMPLE["scores"]]
    costs = [dict(c, task=t) for t in ("H1", "H2", "H3") for c in costs]
    passed, lines = judge_costs(costs, scores, "demo")
    print("[costs] expect pass=True")
    print("\n".join(lines))
    ok &= passed
    print("SELFTEST", "OK" if ok else "FAILED")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scores", nargs="?", help="raw judge scores JSON/CSV")
    ap.add_argument("--costs", help="section-B cost tally JSON")
    ap.add_argument("--floor", type=float, default=30.0)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.scores and not args.costs:
        ap.error("give a scores file, --costs, or --selftest")
    try:
        if not math.isfinite(args.floor) or args.floor < 30:
            raise ValueError("floor cannot weaken the 30-point standard")
        results = []
        scores = None
        if args.scores:
            scores = load_scores(args.scores)
            passed, lines = judge_beauty(scores,
                                         floor=args.floor)
            print("\n".join(lines))
            results.append(passed)
        if args.costs:
            with open(args.costs, encoding="utf-8") as f:
                document = json.load(f)
            passed, lines = judge_costs(document["costs"], scores,
                                        document.get("run_id"), floor=args.floor)
            print("\n".join(lines))
            results.append(passed)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as e:
        print(f"input error: {e}", file=sys.stderr)
        return 2
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
