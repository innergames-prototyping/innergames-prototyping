"""Run playtime_recompute.py on copies of fake runs and check its verdicts and report.
Without a timings file the recomputed clocks equal the run's own, so every verdict must equal the
run's headline verdict: null without a target or without a tolerance (contract v2.4).
usage: python recompute_tests.py <playtime_recompute.py> <good_out> [<good_out> ...]"""
import json, os, shutil, subprocess, sys, tempfile

script, goods = sys.argv[1], sys.argv[2:]
tmp = tempfile.mkdtemp()
ok_all = True
for i, src in enumerate(goods):
    run = os.path.join(tmp, f"run{i}")
    shutil.copytree(src, run)
    p = subprocess.run([sys.executable, "-I", script, run], capture_output=True, text=True)
    H = json.load(open(os.path.join(src, "headline.json")))
    want = {e["player_count"]: e["verdict"] for e in H["playtime"]}
    problems = [] if p.returncode == 0 else [f"exit {p.returncode}: {p.stderr.strip()[-300:]}"]
    if not problems:
        got = json.load(open(os.path.join(run, "_check", "playtime_recompute", "playtime_recomputed.json")))
        for r in got["by_player_count"]:
            for k in ("verdict_run", "verdict_recomputed"):
                if r[k] != want.get(r["player_count"]):
                    problems.append(f"{r['player_count']}p {k} {r[k]!r}, headline {want.get(r['player_count'])!r}")
        if "None%" in p.stdout:
            problems.append("report prints 'None%'")
    ok_all &= not problems
    print(f"{'PASSED' if not problems else 'BROKEN'}  {src}  tolerance={H['targets']['tolerance_pct']} {problems}")
print("\nALL PASSED" if ok_all else "\nSOME BROKEN")
sys.exit(0 if ok_all else 1)
