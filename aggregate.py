"""Combine results/run_*.json -> results/results_tables.md and results/results_all.json"""
import json, glob, os, statistics, platform, datetime, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "lab"))
from experiment import P, SYNC_DELAY, SETTLE
R = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "results", "run_*.json")))]
def tot(p, k, f): return sum(r["log"][k][f] for r in R if r["process"] == p)
names = {"S1": "S1 Deployed, not served", "S2": "S2 Partial deployment", "S3": "S3 Overwritten by HA sync", "S4": "S4 False rollback", "S5": "S5 Wrong target (inventory mislabel)", "S6": "S6 Unmet dependency"}
L = ["# Verified change automation — laboratory results", "", f"Aggregated {datetime.datetime.now().isoformat(timespec='seconds')} on {platform.platform()}, Python {platform.python_version()}",
     f"5 seeds (11,22,33,44,55); per run 20 HA pairs (40 devices), 200 changes (certificate / configuration / upgrade). Fault rates {P}; HA sync delay {SYNC_DELAY}s; settle interval {SETTLE}s.", "",
     "| Silent-failure class | Injected | Detected — exit-code baseline | Detected — verification model |", "|---|---|---|---|"]
for k, n in names.items(): L.append(f"| {n} | {tot('verified', k, 'injected')} | {tot('baseline', k, 'detected')} | {tot('verified', k, 'detected')} |")
ti = sum(tot('verified', k, 'injected') for k in names); tb = sum(tot('baseline', k, 'detected') for k in names); tv = sum(tot('verified', k, 'detected') for k in names)
L.append(f"| **Total** | **{ti}** | **{tb}** | **{tv}** |")
V = [r for r in R if r["process"] == "verified"]
oc = {}
for r in V:
    for k, v in r["outcomes"].items(): oc[k] = oc.get(k, 0) + v
hc = sum(r["healthy_changes"] for r in V); fa = sum(r["false_alarms"] for r in V)
s3 = tot('verified', 'S3', 'injected'); s3i = sum(r["s3_caught_without_settle"] for r in V)
L += ["", "| Measure (verification model) | Value |", "|---|---|",
      f"| Outcome states over {sum(oc.values())} changes | " + ", ".join(f"{k}: {v}" for k, v in sorted(oc.items())) + " |",
      f"| False alarms on fault-free changes | {fa} of {hc} |",
      f"| S3 overwrites caught by an immediate check (no settle interval) | {s3i} of {s3} |",
      f"| Median verification overhead per change (ms) | {statistics.median([r['median_ms_per_change'] for r in V]):.1f} |"]
json.dump(R, open(os.path.join(HERE, "results", "results_all.json"), "w"), indent=2)
open(os.path.join(HERE, "results", "results_tables.md"), "w").write("\n".join(L)); print("\n".join(L))
