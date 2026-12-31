# Verified change automation — laboratory results

Aggregated 2026-12-31T18:14:03 on Linux-6.8.0-149-generic-x86_64-with-glibc2.35, Python 3.10.12
5 seeds (11,22,33,44,55); per run 20 HA pairs (40 devices), 200 changes (certificate / configuration / upgrade). Fault rates {'S1': 0.08, 'S2': 0.08, 'S3': 0.08, 'S6': 0.08, 'S5': 0.05, 'upgrade_fail': 0.15, 'rollback_silent': 0.5}; HA sync delay 0.05s; settle interval 0.25s.

| Silent-failure class | Injected | Detected — exit-code baseline | Detected — verification model |
|---|---|---|---|
| S1 Deployed, not served | 23 | 0 | 23 |
| S2 Partial deployment | 19 | 0 | 19 |
| S3 Overwritten by HA sync | 22 | 0 | 22 |
| S4 False rollback | 18 | 0 | 18 |
| S5 Wrong target (inventory mislabel) | 52 | 0 | 52 |
| S6 Unmet dependency | 26 | 0 | 26 |
| **Total** | **160** | **0** | **160** |

| Measure (verification model) | Value |
|---|---|
| Outcome states over 1000 changes | HALTED: 78, MISMATCH: 64, UNVERIFIED_ROLLBACK: 18, VERIFIED_ROLLBACK: 21, VERIFIED_SUCCESS: 819 |
| False alarms on fault-free changes | 0 of 819 |
| S3 overwrites caught by an immediate check (no settle interval) | 0 of 22 |
| Median verification overhead per change (ms) | 151.5 |