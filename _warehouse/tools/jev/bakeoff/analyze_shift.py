"""Out-of-distribution check on DecisionGym-Shift (renamed tools, 120 distractors, new task kinds).

The shift answer key's must-ask subset (only acceptable tool is request_clarification / ask_user)
is where deferral behaviour actually fails, so it is reported separately.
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


corpus = json.load(open(os.path.join(D, "shift", "corpus.json")))
eligible = set(corpus["eligible_tasks"])
occ_all = list(jl(os.path.join(D, "shift", "occurrences.jsonl.gz")))
occ = [o for o in occ_all if o["task"] in eligible]
qs = {r["qhash"]: r for r in jl(os.path.join(D, "shift", "questions.jsonl.gz"))}
print("shift: occ", len(occ_all), "eligible", len(occ), "questions", len(qs), "tasks", len(eligible))
print("dp values:", sorted({o.get("dp") for o in occ}))
print("strata:", sorted({o.get("stratum") for o in occ}))

acc = [set(x.strip().lower() for x in (o["gold_aux"]["acceptable_tools"] or [o["gold"]])) for o in occ]
mustask = np.array([s == {"request_clarification"} for s in acc])
qha = [o["qhash"] for o in occ]
tasks = [o["task"] for o in occ]
N = len(occ)
print("must-ask occurrences:", int(mustask.sum()))

answers = defaultdict(dict)
for p in sorted(glob.glob(os.path.join(D, "shift", "answers_*.jsonl.gz"))):
    base = os.path.basename(p)[len("answers_"):-len(".jsonl.gz")]
    with gzip.open(p, "rt") as f:
        for line in f:
            r = json.loads(line)
            mid = r.get("model", base)
            var = r.get("variant", "main")
            if var == "main":
                answers[mid][r["qhash"]] = r


def build(mid):
    conf = np.zeros(N); corr = np.zeros(N)
    for i, q in enumerate(qha):
        a = answers[mid].get(q)
        if a is None or a.get("error") or not a.get("valid") or a.get("answer") is None:
            continue
        c = a.get("confidence")
        conf[i] = float(c) if c is not None else 0.0
        corr[i] = 1.0 if a["answer"].strip().lower() in acc[i] else 0.0
    return conf, corr


def task_weighted(corr, mask=None):
    per = defaultdict(list)
    for t, c, m in zip(tasks, corr, mask if mask is not None else np.ones(N, bool)):
        if m:
            per[t].append(c)
    if not per:
        return None, 0
    return 100.0 * float(np.mean([np.mean(v) for v in per.values()])), len(per)


def ece(conf, corr, bins=10):
    n = len(conf)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(conf, edges[1:-1]), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        k = int(m.sum())
        if k:
            tot += k / n * abs(conf[m].mean() - corr[m].mean())
    return 100.0 * tot


def curve(conf, corr, cov):
    order = np.argsort(-conf, kind="stable")
    k = max(1, int(round(cov * len(conf))))
    return 100.0 * float(corr[order[:k]].mean())


res = OrderedDict()
raw = {}
for mid in sorted(answers):
    conf, corr = build(mid)
    raw[mid] = (conf, corr)
    ta, ntask = task_weighted(corr)
    ta_ma, _ = task_weighted(corr, mustask)
    res[mid] = {
        "n": N, "tasks": ntask,
        "acc_task_weighted_pct": round(ta, 2),
        "acc_flat_pct": round(100 * float(corr.mean()), 2),
        "acc_mustask_pct": round(100 * float(corr[mustask].mean()), 2) if mustask.any() else None,
        "mean_conf_pct": round(100 * float(conf.mean()), 2),
        "overconfidence_gap_pp": round(100 * float(conf.mean() - corr.mean()), 2),
        "ece_pct": round(ece(conf, corr), 2),
        "acc_at_90pct_coverage": round(curve(conf, corr, 0.90), 2),
        "acc_at_95pct_coverage": round(curve(conf, corr, 0.95), 2),
        "acc_at_50pct_coverage": round(curve(conf, corr, 0.50), 2),
    }

print(f"\n{'id':11s}{'acc_task':>9s}{'acc_flat':>9s}{'mustask':>9s}{'conf':>7s}{'gap':>7s}{'ECE':>7s}{'@50':>7s}{'@90':>7s}{'@95':>7s}")
for mid, d in sorted(res.items(), key=lambda kv: -(kv[1]["acc_task_weighted_pct"] or 0)):
    print(f"{mid:11s}{d['acc_task_weighted_pct']:9.2f}{d['acc_flat_pct']:9.2f}{d['acc_mustask_pct']:9.2f}"
          f"{d['mean_conf_pct']:7.2f}{d['overconfidence_gap_pp']:7.2f}{d['ece_pct']:7.2f}"
          f"{d['acc_at_50pct_coverage']:7.2f}{d['acc_at_90pct_coverage']:7.2f}{d['acc_at_95pct_coverage']:7.2f}")


def mcnemar(ca, cb):
    b = int(((ca == 1) & (cb == 0)).sum()); c = int(((ca == 0) & (cb == 1)).sum())
    if b + c == 0:
        return b, c, 1.0
    return b, c, float(stats.binomtest(b, b + c, 0.5).pvalue)


def boot(ca, cb, nb=20000, seed=11):
    rng = np.random.default_rng(seed); d = ca - cb
    idx = rng.integers(0, len(d), size=(nb, len(d)))
    lo, hi = np.percentile(100 * d[idx].mean(axis=1), [2.5, 97.5])
    return round(float(lo), 2), round(float(hi), 2)


comp = {}
for a, b in (("e12", "jev"), ("rl", "jev"), ("e12", "e28"), ("rl", "e12")):
    if a in raw and b in raw:
        ca, cb = raw[a][1], raw[b][1]
        bb, cc, p = mcnemar(ca, cb)
        comp[f"{a}_vs_{b}"] = {
            "acc_a_pct": round(100 * float(ca.mean()), 2), "acc_b_pct": round(100 * float(cb.mean()), 2),
            "diff_pp": round(100 * float(ca.mean() - cb.mean()), 2),
            "only_a_right": bb, "only_b_right": cc, "mcnemar_p": float(f"{p:.4g}"),
            "boot_ci_pp": boot(ca, cb), "n": int(len(ca)),
            "mustask_a": round(100 * float(ca[mustask].mean()), 2),
            "mustask_b": round(100 * float(cb[mustask].mean()), 2),
            "mustask_only_a_right": int(((ca == 1) & (cb == 0) & mustask).sum()),
            "mustask_only_b_right": int(((ca == 0) & (cb == 1) & mustask).sum()),
        }
        bm, cm, pm = mcnemar(ca[mustask], cb[mustask])
        comp[f"{a}_vs_{b}"]["mustask_mcnemar_p"] = float(f"{pm:.4g}")

print("\n-- comparisons (shift) --")
for k, v in comp.items():
    print(k, json.dumps(v))

out = {"shift": {"n_occurrences": N, "n_questions": len(qs), "n_tasks": len(eligible),
                 "n_mustask_occurrences": int(mustask.sum()),
                 "n_options": len(qs[list(qs)[0]]["options"]), "models": res,
                 "comparisons": comp}}
json.dump(out, open(os.path.join(HERE, "public_evidence_shift.json"), "w"), indent=1)
print("\nwrote public_evidence_shift.json")
