"""What the proxy logs actually support: p(hard) operating behaviour, route share, cost.

IMPORTANT: these logs carry NO correctness label for the routing decision. `decisions.label`
is "what the strong tier did, where known" (an agreement target, not ground truth), and
`states` has no outcome per step. So per-step accuracy/calibration of Jev on this corpus
CANNOT be computed. Only the router's operating point, cost and end-to-end trial outcome.
"""
import json, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(HERE, "data", "cad")
out = {}

st = pd.read_parquet(os.path.join(C, "states.parquet"))
tr = pd.read_parquet(os.path.join(C, "trials.parquet"))
de = pd.read_parquet(os.path.join(C, "decisions.parquet"))

print("states", st.shape, "trials", tr.shape, "decisions", de.shape)
print("states cols:", list(st.columns))
print("reason values:", st["reason"].value_counts(dropna=False).to_dict())

ph = pd.to_numeric(st["p_hard"], errors="coerce").dropna()
out["routing_states"] = {
    "n_states": int(len(st)),
    "n_with_p_hard": int(len(ph)),
    "p_hard_mean": round(float(ph.mean()), 4),
    "p_hard_median": round(float(ph.median()), 4),
    "p_hard_p10": round(float(ph.quantile(.10)), 4),
    "p_hard_p90": round(float(ph.quantile(.90)), 4),
    "share_hard_at_tau50": round(float((ph >= 0.5).mean()), 4),
    "share_hard_at_tau75": round(float((ph >= 0.75).mean()), 4),
    "share_p_hard_gt_0.95": round(float((ph > 0.95).mean()), 4),
    "share_p_hard_lt_0.05": round(float((ph < 0.05).mean()), 4),
    "distinct_p_hard_values": int(ph.nunique()),
}
# a router's usable resolution: how much mass sits in the ambiguous middle
out["routing_states"]["share_ambiguous_0.3_0.7"] = round(float(((ph >= .3) & (ph <= .7)).mean()), 4)

if "tier" in st:
    out["tier_share"] = {k: round(float(v), 4) for k, v in st["tier"].value_counts(normalize=True).items()}

# ---- trials: end-to-end, the only place an outcome exists
tr["success"] = pd.to_numeric(tr["success"], errors="coerce")
rep = tr[tr["reported_in"].notna()]
print("\nreported trials:", rep.shape, rep["reported_in"].value_counts().to_dict())
agg = (rep.groupby(["reported_in", "harness", "arm"])
          .agg(n=("success", "size"), success=("success", "mean"),
               cost_per_task=("cost_usd", "mean"), agent_s=("agent_s", "mean"),
               strong_share=("strong_share", "mean"))
          .reset_index())
agg["success_pct"] = (100 * agg["success"]).round(1)
print(agg.to_string(index=False))
out["reported_trials"] = agg.drop(columns=["success"]).round(4).to_dict(orient="records")

# ---- decisions: agreement proxy only, no ground truth
d = de.copy()
d["confidence"] = pd.to_numeric(d["confidence"], errors="coerce")
d["agree_b"] = d["agree"].astype(str).str.lower().map({"true": 1.0, "false": 0.0})
pts = {}
for p, g in d.groupby("point"):
    gg = g.dropna(subset=["agree_b"])
    if len(gg) == 0:
        pts[p] = {"n": int(len(g)), "agreement": None}
        continue
    pts[p] = {
        "n": int(len(g)),
        "n_with_label": int(len(gg)),
        "agreement_rate_pct": round(100 * float(gg["agree_b"].mean()), 2),
        "mean_confidence_pct": round(100 * float(gg["confidence"].mean()), 2),
        "overconfidence_vs_agreement_pp": round(
            100 * float(gg["confidence"].mean() - gg["agree_b"].mean()), 2),
        "note": "target is the strong tier's choice, not ground truth",
    }
out["decisions_by_point"] = pts
print("\ndecisions by point:")
for k, v in pts.items():
    print(" ", k, v)

out["caveat"] = ("coding-agent-decisions has no per-step correctness label. `decisions.label` is "
                 "the strong tier's action; `states` has p_hard but no outcome. Per-step accuracy and "
                 "ECE of Jev on coding traffic therefore cannot be computed from this release, only the "
                 "router's operating point and end-to-end trial success.")
json.dump(out, open(os.path.join(HERE, "proxy_log_stats.json"), "w"), indent=1)
print("\nwrote proxy_log_stats.json")
print(json.dumps(out["routing_states"], indent=1))
