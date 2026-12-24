"""Public-evidence bakeoff on JevAgentHarness/AgentDecisionBench (CC BY 4.0).

No API keys, no GPU, no inference: every number here is re-derived from the
published answer files against the published answer keys.
"""
import gzip, json, glob, os, re, math, random, statistics
from collections import defaultdict, OrderedDict

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "adb")
OUT = {}

def jl(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)

# ---------------------------------------------------------------- load
corpus = json.load(open(os.path.join(D, "common_states", "corpus.json")))
eligible = set(corpus["eligible_tasks"])

occ = list(jl(os.path.join(D, "common_states", "occurrences.jsonl.gz")))
qs  = {r["qhash"]: r for r in jl(os.path.join(D, "common_states", "questions.jsonl.gz"))}
models_meta = {r["model"]: r for r in jl(os.path.join(D, "models.jsonl.gz"))}

occ_all = len(occ)
occ = [o for o in occ if o["task"] in eligible]

def acc_set(o):
    return {x.strip().lower() for x in (o["gold_aux"]["acceptable_tools"] or [o["gold"]])}

# answers: model -> qhash -> row
answers = {}
files = sorted(glob.glob(os.path.join(D, "common_states", "answers_*.jsonl.gz")))
for p in files:
    mid = re.match(r"answers_(.+)\.jsonl\.gz$", os.path.basename(p)).group(1)
    answers[mid] = {r["qhash"]: r for r in jl(p)}

def is_correct(o, a):
    if a is None or a.get("error") or not a.get("valid") or a.get("answer") is None:
        return False
    return a["answer"].strip().lower() in acc_set(o)

# ---------------------------------------------------------------- core per-model scoring
def task_accuracy(mid, occurrences):
    """Paper protocol: mean over occurrences within a task, then mean over tasks."""
    per = defaultdict(list)
    for o in occurrences:
        per[o["task"]].append(1.0 if is_correct(o, answers[mid].get(o["qhash"])) else 0.0)
    if not per:
        return None, 0
    return 100.0 * sum(sum(v) / len(v) for v in per.values()) / len(per), len(per)

def ece(conf, corr, bins=10):
    """Expected calibration error, equal-width bins on stated confidence."""
    n = len(conf)
    tot = 0.0
    binrows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(conf) if (lo <= c < hi) or (b == bins - 1 and c == 1.0)]
        if not idx:
            continue
        conf_b = sum(conf[i] for i in idx) / len(idx)
        acc_b = sum(corr[i] for i in idx) / len(idx)
        tot += (len(idx) / n) * abs(conf_b - acc_b)
        binrows.append({"lo": lo, "hi": hi, "n": len(idx), "mean_conf": conf_b, "acc": acc_b})
    return tot, binrows

def acc_at_coverage(conf, corr, cov):
    """Sort by stated confidence desc; accuracy on the top `cov` fraction."""
    order = sorted(range(len(conf)), key=lambda i: -conf[i])
    k = max(1, int(round(cov * len(conf))))
    sel = order[:k]
    return 100.0 * sum(corr[i] for i in sel) / k, k

def cov_at_error_budget(conf, corr, max_err):
    """Largest coverage c whose covered-subset error rate <= max_err."""
    order = sorted(range(len(conf)), key=lambda i: -conf[i])
    run = 0
    best = 0.0
    for k in range(1, len(order) + 1):
        run += corr[order[k - 1]]
        err = 1.0 - run / k
        if err <= max_err:
            best = k / len(order)
        else:
            # allow later points to come back under budget (non-monotone curves)
            pass
    return 100.0 * best

# ---------------------------------------------------------------- build occurrence table
rows = []  # one per (occurrence, model) for paired work
scored = OrderedDict()
for mid in answers:
    conf, corr = [], []
    for o in occ:
        a = answers[mid].get(o["qhash"])
        c = a.get("confidence") if a else None
        conf.append(float(c) if c is not None else 0.0)
        corr.append(1.0 if is_correct(o, a) else 0.0)
    ta, ntask = task_accuracy(mid, occ)
    flat = 100.0 * sum(corr) / len(corr)
    e, binrows = ece(conf, corr)
    d = {
        "n": len(occ), "tasks": ntask,
        "acc_task_weighted_pct": round(ta, 2),
        "acc_flat_pct": round(flat, 2),
        "mean_conf": round(100 * sum(conf) / len(conf), 2),
        "overconfidence_gap_pp": round(100 * sum(conf) / len(conf) - flat, 2),
        "ece_pct": round(100 * e, 2),
        "coverage_curve": {},
        "cov_at_err": {},
        "mean_latency_ms": None,
        "cost_usd_total": None,
        "kind": models_meta.get(mid, {}).get("kind"),
        "name": models_meta.get(mid, {}).get("name"),
    }
    for cov in (0.5, 0.7, 0.8, 0.9, 0.95, 0.99):
        a_c, k = acc_at_coverage(conf, corr, cov)
        d["coverage_curve"][f"{int(cov*100)}%"] = {"acc_pct": round(a_c, 2), "k": k}
    for budget in (0.01, 0.02, 0.05, 0.10):
        d["cov_at_err"][f"{int(budget*100)}%"] = round(cov_at_error_budget(conf, corr, budget), 1)
    lat = [a.get("latency_ms") for a in answers[mid].values() if a.get("latency_ms")]
    d["mean_latency_ms"] = round(statistics.mean(lat), 0) if lat else None
    d["median_latency_ms"] = round(statistics.median(lat), 0) if lat else None
    d["cost_usd_total"] = round(sum((a.get("cost_usd") or 0) for a in answers[mid].values()), 4)
    d["_conf"] = conf; d["_corr"] = corr
    d["_bins"] = binrows
    scored[mid] = d

# ---------------------------------------------------------------- statistics
def mcnemar(corr_a, corr_b):
    b = sum(1 for x, y in zip(corr_a, corr_b) if x == 1 and y == 0)  # a right, b wrong
    c = sum(1 for x, y in zip(corr_a, corr_b) if x == 0 and y == 1)
    n = b + c
    if n == 0:
        return b, c, 1.0
    # exact binomial two-sided
    from math import comb
    p = sum(comb(n, k) for k in range(0, min(b, c) + 1)) * 2 / (2 ** n)
    return b, c, min(1.0, p)

def boot_ci(corr_a, corr_b, n_boot=10000, seed=7):
    rnd = random.Random(seed)
    n = len(corr_a)
    diffs = []
    for _ in range(n_boot):
        idx = [rnd.randrange(n) for _ in range(n)]
        diffs.append(100.0 * sum(corr_a[i] - corr_b[i] for i in idx) / n)
    diffs.sort()
    return round(diffs[int(0.025 * n_boot)], 2), round(diffs[int(0.975 * n_boot)], 2)

def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (100 * (c - m) / d, 100 * (c + m) / d)

COMPARE = [("e12", "jev"), ("e12", "e28"), ("jev", "e28"), ("e12", "rl"), ("jev", "oaidec")]
comparisons = {}
for a, b in COMPARE:
    if a in scored and b in scored:
        ca, cb = scored[a]["_corr"], scored[b]["_corr"]
        bb, cc, p = mcnemar(ca, cb)
        lo, hi = boot_ci(ca, cb)
        comparisons[f"{a}_vs_{b}"] = {
            "acc_a_pct": scored[a]["acc_flat_pct"], "acc_b_pct": scored[b]["acc_flat_pct"],
            "diff_pp": round(scored[a]["acc_flat_pct"] - scored[b]["acc_flat_pct"], 2),
            "only_a_right": bb, "only_b_right": cc,
            "mcnemar_exact_p": p, "bootstrap_95ci_diff_pp": [lo, hi], "n": len(ca),
        }

# power: what a 100-200 decision corpus can resolve
power = {}
for n in (100, 200, 3939):
    # half-width of 95% CI on a difference of two paired proportions, worst case
    power[n] = {
        "se_of_diff_pp_at_p50": round(100 * math.sqrt(2 * 0.25 / n), 2),
        "se_of_diff_pp_at_p90": round(100 * math.sqrt(1.8 * 0.09 / n), 2),
        "min_detectable_diff_pp_95": round(1.96 * 100 * math.sqrt(1.8 * 0.09 / n), 2),
    }
for mid in ("e12", "jev", "e28"):
    k = sum(scored[mid]["_corr"]); n = len(scored[mid]["_corr"])
    lo, hi = wilson(k, n)
    scored[mid]["wilson_95ci_pct"] = [round(lo, 2), round(hi, 2)]
    for nn in (100, 200):
        kl = round(k / n * nn)
        l2, h2 = wilson(kl, nn)
        scored[mid][f"wilson_95ci_at_n{nn}"] = [round(l2, 1), round(h2, 1)]

# dedup robustness: one row per unique qhash
dedup = {}
for mid in ("e12", "jev", "e28"):
    conf, corr = [], []
    for o in occ:
        pass
    seen = set()
    for o in occ:
        if o["qhash"] in seen:
            continue
        seen.add(o["qhash"])
        a = answers[mid].get(o["qhash"])
        conf.append(float(a["confidence"]))
        corr.append(1.0 if is_correct(o, a) else 0.0)
    e, _ = ece(conf, corr)
    dedup[mid] = {"n": len(corr), "acc_flat_pct": round(100 * sum(corr) / len(corr), 2),
                  "ece_pct": round(100 * e, 2),
                  "overconfidence_gap_pp": round(100 * sum(conf) / len(conf) - 100 * sum(corr) / len(corr), 2),
                  "cov90": round(acc_at_coverage(conf, corr, 0.90)[0], 2),
                  "cov95": round(acc_at_coverage(conf, corr, 0.95)[0], 2)}

# ---------------------------------------------------------------- dump
for mid, d in scored.items():
    for k in ("_conf", "_corr", "_bins"):
        d.pop(k)
OUT = {
    "source": "JevAgentHarness/AgentDecisionBench, config common_states (L2 open-loop)",
    "licence": "CC BY 4.0",
    "unit": "occurrence (a decision point inside a recorded trajectory)",
    "n_occurrences_all": occ_all,
    "n_occurrences_eligible": len(occ),
    "n_unique_questions": len(qs),
    "n_eligible_tasks": len(eligible),
    "n_options": len(qs[list(qs)[0]]["options"]),
    "models": scored,
    "comparisons": comparisons,
    "power": power,
    "dedup_robustness": dedup,
}
json.dump(OUT, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "public_evidence_stats.json"), "w"), indent=1)

# ---------------------------------------------------------------- console
print(f"occurrences {occ_all} -> eligible {len(occ)}  questions {len(qs)}  tasks {len(eligible)}  options {OUT['n_options']}")
print(f"{'id':10s} {'name':44s} {'acc_task':>8s} {'acc_flat':>8s} {'conf':>6s} {'gap':>6s} {'ECE':>6s} "
      f"{'@50':>6s} {'@70':>6s} {'@90':>6s} {'@95':>6s} {'cov@2%':>7s}")
for mid, d in sorted(scored.items(), key=lambda kv: -kv[1]["acc_flat_pct"]):
    cc = d["coverage_curve"]
    print(f"{mid:10s} {(d['name'] or '')[:44]:44s} {d['acc_task_weighted_pct']:8.2f} {d['acc_flat_pct']:8.2f} "
          f"{d['mean_conf']:6.2f} {d['overconfidence_gap_pp']:6.2f} {d['ece_pct']:6.2f} "
          f"{cc['50%']['acc_pct']:6.2f} {cc['70%']['acc_pct']:6.2f} {cc['90%']['acc_pct']:6.2f} "
          f"{cc['95%']['acc_pct']:6.2f} {d['cov_at_err']['2%']:7.1f}")
print()
for k, v in comparisons.items():
    print(k, v)
print()
for k, v in power.items():
    print("power n=", k, v)
print()
for k, v in dedup.items():
    print("dedup", k, v)
print()
for mid in ("e12", "jev", "e28"):
    print(mid, "wilson", scored[mid].get("wilson_95ci_pct"), "at100", scored[mid].get("wilson_95ci_at_n100"),
          "at200", scored[mid].get("wilson_95ci_at_n200"))
