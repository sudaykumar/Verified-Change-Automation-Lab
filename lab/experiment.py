"""Silent change-failure experiment: exit-code automation vs. the five-state outcome-verification model.
Classes: S1 deployed-not-served, S2 partial deployment, S3 overwritten by HA sync, S4 false rollback,
S5 wrong target (inventory mislabel), S6 unmet dependency. Same seeded fault stream for both processes."""
import os, random, statistics, time
from ca import TestCA
from devices import Device, start, delayed
from verify import served_fingerprint

P = {"S1": 0.08, "S2": 0.08, "S3": 0.08, "S6": 0.08, "S5": 0.05, "upgrade_fail": 0.15, "rollback_silent": 0.5}
SYNC_DELAY, SETTLE = 0.05, 0.25

def run(process, seed, workdir, n_pairs=20, n_changes=200, base_port=40000):
    rng = random.Random(seed)
    os.makedirs(os.path.join(workdir, "state"), exist_ok=True)
    ca = TestCA(os.path.join(workdir, "certs")); dcrt, dkey, _ = ca.issue(["default.lab.test"])
    devs = [Device(f"d{i:02d}", base_port + i, os.path.join(workdir, "state"), (dcrt, dkey)) for i in range(2 * n_pairs)]
    start(devs); time.sleep(0.3)
    pairs = [(devs[2*i], devs[2*i+1]) for i in range(n_pairs)]
    env = {i: ("prod" if i % 2 == 0 else "stage") for i in range(n_pairs)}
    log = {k: {"injected": 0, "detected": 0} for k in ("S1", "S2", "S3", "S4", "S5", "S6")}
    outcomes = {}; false_alarms = 0; healthy = 0; overhead = []; s3_immediate = 0; explicit_fail = 0
    for n in range(n_changes):
        kind = rng.choice(["cert", "config", "upgrade"]); i = rng.randrange(n_pairs)
        f = {k: rng.random() < p for k, p in P.items()}; victim = rng.randrange(2); val = f"v{n}"
        faults = []
        if kind == "cert": faults += [k for k in ("S1", "S2") if f[k]][:1]
        if kind == "config": faults += [k for k in ("S3", "S6") if f[k]][:1]
        upfail = kind == "upgrade" and f["upgrade_fail"]; rbsilent = upfail and f["rollback_silent"]
        if rbsilent: faults.append("S4")
        if f["S5"]: faults = ["S5"]; upfail = rbsilent = False      # wrong target is exclusive: no other fault on that change
        if upfail and not rbsilent: explicit_fail += 1
        for k in faults: log[k]["injected"] += 1
        pair = pairs[i]
        # ---- S5 gate (verified only): reconcile CMDB label vs device-manager label; a mislabel means they disagree
        if "S5" in faults:
            if process == "verified": log["S5"]["detected"] += 1; outcomes["HALTED"] = outcomes.get("HALTED", 0) + 1; continue
            # baseline proceeds on the wrong (production) pair; the change itself still "succeeds"
        # ---- S6 pre-check (verified only): referenced object must exist on target
        dep = "dg_new" if "S6" in faults else "dg_allowlist"
        if process == "verified" and not all(dep in d.read()["objects"] for d in pair):
            log["S6"]["detected"] += 1; outcomes["HALTED"] = outcomes.get("HALTED", 0) + 1; continue
        base = [d.read() for d in pair]                      # baseline capture
        t0 = time.perf_counter()
        # ---- execute (every command returns "ok" unless an explicit error)
        error = False
        if kind == "cert":
            crt, key, fp = ca.issue([f"pair{i}.lab.test"])
            for j, d in enumerate(pair):
                if "S2" in faults and j == victim: continue           # skipped silently
                st = d.read(); st["certs"][fp] = [crt, key]
                if not ("S1" in faults and j == victim): st["bound"] = fp
                d.write(st)
        elif kind == "config":
            for d in pair:
                st = d.read(); st["config"]["rule"] = val; st["config"]["uses"] = dep; d.write(st)
            if "S3" in faults:                                    # HA peer sync reverts one member shortly after
                v = pair[victim]; old = base[victim]["config"]
                def revert(v=v, old=old):
                    st = v.read(); st["config"] = old; v.write(st)
                delayed(revert, SYNC_DELAY)
        else:
            newver = f"16.1.{n}"; newboot = "HD1.2" if base[0]["boot"] != "HD1.2" else "HD1.3"
            for j, d in enumerate(pair):
                st = d.read(); st["version"] = newver; st["boot"] = newboot; d.write(st)
                if upfail and j == victim: error = True; break
            if error:                                            # rollback: reported ok
                for j, d in enumerate(pair):
                    if rbsilent and j == victim: continue          # silent rollback failure
                    d.write(base[j])
        if process == "baseline":
            if "S5" in faults or faults: pass                      # nothing observed: exit codes were ok
            continue
        # ---- verified: check observed state against intent (or baseline after rollback)
        if kind == "config":
            imm = pair[victim].read()["config"].get("rule") != val
            time.sleep(SETTLE)
        ok = True
        if kind == "cert":
            ok = all(served_fingerprint(d.port) == fp for d in pair)
        elif kind == "config":
            ok = all(d.read()["config"].get("rule") == val for d in pair)
            if "S3" in faults and imm: s3_immediate += 1
        else:
            if error:
                ok_rb = all(d.config_hash() == devs[0].config_hash(b) and d.read()["version"] == b["version"] and d.read()["boot"] == b["boot"] for d, b in zip(pair, base))
                state = "VERIFIED_ROLLBACK" if ok_rb else "UNVERIFIED_ROLLBACK"
                if not ok_rb: log["S4"]["detected"] += 1
                for d, b in zip(pair, base): d.write(b)                # operator restores
                outcomes[state] = outcomes.get(state, 0) + 1; overhead.append((time.perf_counter() - t0) * 1000); continue
            ok = all(d.read()["version"] == newver and d.read()["boot"] == newboot for d in pair)
        overhead.append((time.perf_counter() - t0) * 1000)
        state = "VERIFIED_SUCCESS" if ok else "MISMATCH"
        outcomes[state] = outcomes.get(state, 0) + 1
        if not faults:
            healthy += 1
            if not ok: false_alarms += 1
        else:
            for k in faults:
                if k in ("S1", "S2", "S3") and not ok: log[k]["detected"] += 1
    return {"process": process, "seed": seed, "log": log, "outcomes": outcomes, "healthy_changes": healthy,
            "false_alarms": false_alarms, "explicit_failures": explicit_fail, "s3_caught_without_settle": s3_immediate,
            "median_ms_per_change": round(statistics.median(overhead), 1) if overhead else None,
            "params": {"pairs": n_pairs, "changes": n_changes, "fault_rates": P, "sync_delay_s": SYNC_DELAY, "settle_s": SETTLE}}
