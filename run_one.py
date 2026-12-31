"""python run_one.py verified 11  -> results/run_verified_11.json"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "lab"))
from experiment import run
p, s = sys.argv[1], int(sys.argv[2])
port = 40000 + (0 if p == "baseline" else 100) + s * 300
r = run(p, s, os.path.join(HERE, "work", f"{p}_{s}"), base_port=port)
json.dump(r, open(os.path.join(HERE, "results", f"run_{p}_{s}.json"), "w"), indent=2); print(r)
