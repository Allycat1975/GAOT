"""Public-evidence bakeoff on JevAgentHarness/AgentDecisionBench (CC BY 4.0).

No API keys, no GPU, no inference: every number here is re-derived from the published
answer files against the published answer keys.
"""
import gzip, json, glob, os, re, math
from collections import defaultdict, OrderedDict
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data", "adb")


def jl(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


# ---------------------------------------------------------------- load
corpus = json.load(open(os.path.join(D, "common_states", "corpus.json")))
eligible = set(corpus["eligible_tasks"])
occ_all_rows = list(jl(os.path.join(D, "common_states", "occurrences.jsonl.gz")))
qs = {r["qhash"]: r for r in jl(os.path.join(D, "common_states", "questions.jsonl.gz"))}
models_meta = {r["model"]: r for r in jl(os.path.join(D, "models.jsonl.gz"))}
occ = [o for o in occ_all_rows if o["task"] in eligible]

acc_sets = [set(x.strip().lower() for x in (o["gold_aux"]["acceptable_tools"] or [o["gold"]])) for o in occ]
qhashes = [o["qhash"] for o in occ]
tasks = [o["task"] for o in occ]
N = len(occ)

answers = {}
for p in sorted(glob.glob(os.path.join(D, "common_states", "answers_*.jsonl.gz"))):
    mid = re.match(r"answers_(.+)\.jsonl\.gz$", os.path.basename(p)).group(1)
    answers[mid] = {r["qhash"]: r for r in jl(p)}


def build(mid):
    conf = np.zeros(N); corr = np.zeros(N)
    for i, q in enumerate(qhashes):
        a = answers[mid].get(q)
        if a is None or a.get("error") or not a.get("valid") or a.get("answer") is None:
            continue
        c = a.get("confidence")
        conf[i] = float(c) if c is not None else 0.0
        corr[i] = 1.0 if a["answer"].strip().lower() in acc_sets[i] else 0.0
    lat = np.array([a["latency_ms"] for a in answers[mid].values() if a.get("latency_ms")] or [0.0])
    cost = sum((a.get("cost_usd") or 0) for a in answers[mid].values())
    return conf, corr, lat, cost


def task_weighted(corr):
    per = defaultdict(list)
    for t, c in zip(tasks, corr):
        per[t].append(c)
    return 100.0 * float(np.mean([np.mean(v) for v in per.values()])), len(per)


def ece(conf, corr, bins=10):
    n = len(conf)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(conf, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    rows = []
    for b in range(bins):
        m = idx == b
        k = int(m.sum())
        if k == 0:
            continue
        mc, ac = conf[m].mean(), corr[m].mean()
        tot += k / n * abs(mc - ac)
        rows.append({"bin": f"{edges[b]:.1f}-{edges[b+1]:.1f}", "n": k,
                     "mean_conf_pct": round(100 * float(mc), 2), "acc_pct": round(100 * float(ac), 2),
                     "gap_pp": round(100 * float(mc - ac), 2)})
    return 100.0 * tot, rows


def curve(conf, corr, cov):
    order = np.argsort(-conf, kind="stable")
    k = max(1, int(round(cov * len(conf))))
    return 100.0 * float(corr[order[:k]].mean()), k


def cov_at_budget(conf, corr, budget):
    order = np.argsort(-conf, kind="stable")
    c = corr[order]
    err = 1.0 - np.cumsum(c) / np.arange(1, len(c) + 1)
    ok = np.where(err <= budget)[0]
    return 100.0 * (int(ok.max()) + 1) / len(c) if len(ok) else 0.0


scored = OrderedDict()
for mid in answers:
    conf, corr, lat, cost = build(mid)
    ta, ntask = task_weighted(corr)
    flat = 100.0 * float(corr.mean())
    e, binrows = ece(conf, corr)
    mean_conf = 100.0 * float(conf.mean())
    scored[mid] = {
        "name": models_meta.get(mid, {}).get("name"),
        "kind": models_meta.get(mid, {}).get("kind"),
        "n": N, "tasks": ntask,
        "acc_task_weighted_pct": round(ta, 2),
        "acc_flat_pct": round(flat, 2),
        "mean_conf_pct": round(mean_conf, 2),
        "overconfidence_gap_pp": round(mean_conf - flat, 2),
        "ece_pct": round(e, 2),
        "brier": round(float(np.mean((conf - corr) ** 2)), 5),
        "coverage_curve": {f"{int(c*100)}%": {"acc_pct": round(curve(conf, corr, c)[0], 2),
                                              "k": curve(conf, corr, c)[1]}
                           for c in (0.5, 0.7, 0.8, 0.9, 0.95, 0.99)},
        "coverage_at_error_budget": {f"<={int(b*100)}%": round(cov_at_budget(conf, corr, b), 1)
                                     for b in (0.01, 0.02, 0.05, 0.10)},
        "mean_latency_ms": round(float(lat.mean()), 0),
        "median_latency_ms": round(float(np.median(lat)), 0),
        "cost_usd_total": round(cost, 4),
        "cost_usd_per_decision": round(cost / N, 7),
        "calibration_bins": binrows,
        "_conf": conf, "_corr": corr,
    }


# ---------------------------------------------------------------- paired tests
def mcnemar_exact(ca, cb):
    b = int(((ca == 1) & (cb == 0)).sum())
    c = int(((ca == 0) & (cb == 1)).sum())
    if b + c == 0:
        return b, c, 1.0
    return b, c, float(stats.binomtest(b, b + c, 0.5).pvalue)


def boot_ci(ca, cb, n_boot=20000, seed=7):
    rng = np.random.default_rng(seed)
    d = ca - cb
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    lo, hi = np.percentile(100.0 * d[idx].mean(axis=1), [2.5, 97.5])
    return round(float(lo), 2), round(float(hi), 2)


COMPARE = [("e12", "jev"), ("e12", "e28"), ("jev", "e28"), ("e12", "rl"),
           ("jev", "oaidec"), ("e12", "oaidec"), ("e12", "openjevhf"), ("e12", "sl27b")]
comparisons = {}
for a, b in COMPARE:
    if a not in scored or b not in scored:
        continue
    ca, cb = scored[a]["_corr"], scored[b]["_corr"]
    bb, cc, p = mcnemar_exact(ca, cb)
    lo, hi = boot_ci(ca, cb)
    comparisons[f"{a}_vs_{b}"] = {
        "name_a": scored[a]["name"], "name_b": scored[b]["name"],
        "acc_a_pct": scored[a]["acc_flat_pct"], "acc_b_pct": scored[b]["acc_flat_pct"],
        "diff_pp": round(scored[a]["acc_flat_pct"] - scored[b]["acc_flat_pct"], 2),
        "only_a_right": bb, "only_b_right": cc,
        "mcnemar_exact_p": float(f"{p:.4g}"),
        "bootstrap_95ci_diff_pp": [lo, hi], "n_pairs": len(ca),
        "significant_at_0.05": bool(p < 0.05),
    }

# accuracy-at-coverage paired comparison (90% coverage subset)
curve_compare = {}
for a, b in (("e12", "jev"), ("e12", "e28")):
    ka = scored[a]["coverage_curve"]["90%"]
    kb = scored[b]["coverage_curve"]["90%"]
    curve_compare[f"{a}_vs_{b}"] = {
        "acc_at_90pct_coverage_a": ka["acc_pct"], "acc_at_90pct_coverage_b": kb["acc_pct"],
        "diff_pp": round(ka["acc_pct"] - kb["acc_pct"], 2),
        "k_covered": ka["k"],
        # each model covers its own top-90% subset, so this is not a paired test:
        "note": "each model selects its own covered subset; the subsets differ, "
                "so this difference is unpaired and its CI follows the binomial, not McNemar",
        "ci95_halfwidth_pp": round(1.96 * 100 * math.sqrt(0.09 * 0.91 / ka["k"]), 2),
    }

# ---------------------------------------------------------------- power / CI width
power = {}
for n in (100, 200, 1000, N):
    power[str(n)] = {
        "se_diff_pp_worst_case_p50": round(100 * math.sqrt(2 * 0.25 / n), 2),
        "ci95_halfwidth_pp_p50": round(1.96 * 100 * math.sqrt(2 * 0.25 / n), 2),
        "min_detectable_diff_pp_p90_vs_p85": round(1.96 * 100 * math.sqrt((0.9 * .1 + .85 * .15) / n), 2),
        "min_detectable_diff_pp_p95_vs_p90": round(1.96 * 100 * math.sqrt((0.95 * .05 + .90 * .10) / n), 2),
    }

for mid in ("e12", "jev", "e28"):
    k = int(scored[mid]["_corr"].sum()); n = N
    lo, hi = stats.beta.ppf([0.025, 0.975], k + 0.5, n - k + 0.5)
    scored[mid]["ci95_pct"] = [round(100 * float(lo), 2), round(100 * float(hi), 2)]
    for nn in (100, 200):
        kk = (k / n) * nn
        lo2, hi2 = stats.beta.ppf([0.025, 0.975], kk + 0.5, nn - kk + 0.5)
        scored[mid][f"ci95_at_n{nn}_pct"] = [round(100 * float(lo2), 1), round(100 * float(hi2), 1)]

# ---------------------------------------------------------------- dedup robustness
seen = set(); keep = []
for i, q in enumerate(qhashes):
    if q in seen:
        continue
    seen.add(q); keep.append(i)
keep = np.array(keep)
dedup = {}
for mid in ("e12", "jev", "e28", "rl", "oaidec"):
    conf = scored[mid]["_conf"][keep]; corr = scored[mid]["_corr"][keep]
    e, _ = ece(conf, corr)
    dedup[mid] = {"n_unique_questions": int(len(keep)),
                  "acc_pct": round(100 * float(corr.mean()), 2),
                  "ece_pct": round(e, 2),
                  "overconfidence_gap_pp": round(100 * float(conf.mean() - corr.mean()), 2),
                  "acc_at_90pct_coverage": round(curve(conf, corr, 0.90)[0], 2),
                  "acc_at_95pct_coverage": round(curve(conf, corr, 0.95)[0], 2)}
dca, dcb, dp = mcnemar_exact(scored["e12"]["_corr"][keep], scored["jev"]["_corr"][keep])
dedup_comparison = {"e12_only_right": dca, "jev_only_right": dcb, "mcnemar_p": float(f"{dp:.4g}")}

# ---------------------------------------------------------------- keep binned detail
bins_out = {m: scored[m]["calibration_bins"] for m in ("jev", "e12", "e28", "rl", "oaidec")}
for m in scored:
    scored[m].pop("_conf"); scored[m].pop("_corr")

OUT = {
    "source": {
        "dataset": "JevAgentHarness/AgentDecisionBench",
        "config": "common_states (L2, open-loop)",
        "licence": "CC BY 4.0",
        "url": "https://huggingface.co/datasets/JevAgentHarness/AgentDecisionBench",
        "paper": "arXiv 2610.21412",
        "decision_point": "tool_select ('Which tool should the agent call next?')",
        "unit": "occurrence = one decision point inside a recorded trajectory",
        "domain_note": "DecisionGym customer-service agent traffic. NOT GAOT work units.",
    },
    "schema": {
        "questions": ["qhash", "state", "options", "descriptions"],
        "answer_key": ["task", "source", "step", "qhash", "gold", "gold_aux.acceptable_tools",
                       "gold_aux.acceptable_tools_unfiltered", "gold_status", "dp", "stratum",
                       "label_provenance"],
        "answers": ["model", "qhash", "answer", "confidence", "valid", "error", "attempts",
                    "requests", "cost_usd", "latency_ms", "wall_ms"],
        "n_occurrences_all": len(occ_all_rows),
        "n_occurrences_eligible": N,
        "n_unique_questions": len(qs),
        "n_eligible_tasks": len(eligible),
        "n_models_with_answers": len(answers),
        "n_options_per_question": len(qs[list(qs)[0]]["options"]),
        "scoring_rule": "correct iff answer in gold_aux.acceptable_tools (trimmed, case-insensitive); "
                        "invalid/error/missing counts wrong",
    },
    "models": scored,
    "calibration_bins": bins_out,
    "comparisons": comparisons,
    "accuracy_at_coverage_comparison": curve_compare,
    "power": power,
    "dedup_robustness": dedup,
    "dedup_comparison": dedup_comparison,
}
json.dump(OUT, open(os.path.join(HERE, "public_evidence_stats.json"), "w"), indent=1)

print(f"occ {len(occ_all_rows)} -> eligible {N} | questions {len(qs)} | tasks {len(eligible)} | "
      f"options {OUT['schema']['n_options_per_question']} | models {len(answers)}")
print(f"{'id':11s}{'name':42s}{'acc_task':>9s}{'acc_flat':>9s}{'conf':>7s}{'gap':>7s}{'ECE':>7s}"
      f"{'@50':>7s}{'@70':>7s}{'@90':>7s}{'@95':>7s}{'cov@2%':>8s}")
for mid, d in sorted(scored.items(), key=lambda kv: -kv[1]["acc_flat_pct"]):
    cc = d["coverage_curve"]
    print(f"{mid:11s}{(d['name'] or '')[:42]:42s}{d['acc_task_weighted_pct']:9.2f}{d['acc_flat_pct']:9.2f}"
          f"{d['mean_conf_pct']:7.2f}{d['overconfidence_gap_pp']:7.2f}{d['ece_pct']:7.2f}"
          f"{cc['50%']['acc_pct']:7.2f}{cc['70%']['acc_pct']:7.2f}{cc['90%']['acc_pct']:7.2f}"
          f"{cc['95%']['acc_pct']:7.2f}{d['coverage_at_error_budget']['<=2%']:8.1f}")
print("\n-- jev bins --")
for b in bins_out["jev"]: print(b)
print("\n-- e12 bins --")
for b in bins_out["e12"]: print(b)
print("\n-- comparisons --")
for k, v in comparisons.items(): print(k, json.dumps(v))
print("\n-- curve compare --")
for k, v in curve_compare.items(): print(k, json.dumps(v))
print("\n-- power --")
for k, v in power.items(): print(k, v)
print("\n-- dedup --")
for k, v in dedup.items(): print(k, v)
print("dedup comparison", dedup_comparison)
print("\n-- wilson --")
for mid in ("e12", "jev", "e28"):
    print(mid, scored[mid]["ci95_pct"], scored[mid]["ci95_at_n100_pct"], scored[mid]["ci95_at_n200_pct"])
print("\n-- cost/latency --")
for mid, d in scored.items():
    print(f"{mid:11s} lat_med={d['median_latency_ms']:>6} ms  cost/dec=${d['cost_usd_per_decision']:.7f}")
