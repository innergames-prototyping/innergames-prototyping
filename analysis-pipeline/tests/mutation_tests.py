"""Break a copy of the compliant fake run in one way at a time and check the validator catches it.
v1.3 (contract v2.2): adds d1_source, the id exemption in readings/strategies, and RUNLOG files_failed.
v1.4 (contract v2.3): duration table and event durations, D11, outcome modes, focus items, test-id repeats,
per-engine D8 baselines, archives as game material.
Player counts and targets from the rules: D4 and D7 at the largest player count, a target without
tolerance, no target.
v1.5 (contract v2.4): B0 and names starting with a digit, arm-form ids for test and debug games,
superseded batches, games without scores, and the headline's shape (H0).
Kit v5.4: target shapes, manifest values of the wrong type, and the play-time-only target (H0, S1, H2);
numbers past Python's int-string limit (P1, P2, M3, M5, Z5, L1, D4).
usage: python mutation_tests.py <good_competitive_out> <check_outputs.py> <good_cooperative_out>
       <good_no_tolerance_out> <good_no_target_out>"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile

good, checker, good_coop, good_no_tol, good_no_target = sys.argv[1:6]
BASES = {None: good, "coop": good_coop, "no_tolerance": good_no_tol, "no_target": good_no_target}
ORDER = ["REPORT.md", "headline.json", "summary.json", "run_manifest.json", "D01_rules_dossier.md",
         "D01_board_layout.json", "D02_engine_v1.py", "D02_engine_v2.py", "D02_run.py", "D03_playtime_model.md",
         "D03_duration_table.json", "D04_single_vs_batch.md", "D05_playtime.md", "D06_game_statistics.md",
         "D07_self_audit.md", "D08_exploits_and_rulebook_audit.md", "D09_limitations.md", "D10_designer_questions.md",
         "D11_data_needed.md",
         "per_game_D04.jsonl.zip", "per_game_D05.jsonl.zip", "per_game_D07.jsonl.zip", "per_game_D08.jsonl.zip",
         "per_game_other.jsonl.zip", "events_D04.jsonl.zip", "events_D05.jsonl.zip", "events_D07.jsonl.zip",
         "events_D08.jsonl.zip"]


def runlog(games, failed="none"):
    return (f"RUNLOG: phases=10 interpretations=1 games_simulated={games} files_failed={failed} "
            f"files_written={','.join(ORDER)}")


def run(folder, *extra):
    p = subprocess.run([sys.executable, "-I", checker, folder, "--json", os.path.join(os.path.dirname(folder), "r.json"), *extra],
                       capture_output=True, text=True)
    if not os.path.exists(os.path.join(os.path.dirname(folder), "r.json")):    # the check crashed: show its exit, go on
        return p.returncode, set(), {}
    rep = json.load(open(os.path.join(os.path.dirname(folder), "r.json")))
    return p.returncode, {(i["id"], i["level"]) for i in rep["items"]}, rep


def edit_json(path, fn):
    d = json.load(open(path)); fn(d); open(path, "w").write(json.dumps(d))


def rezip(path, member, lines):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, "".join(lines))


def read_lines(path):
    with zipfile.ZipFile(path) as zf:
        return zf.read(zf.namelist()[0]).decode().splitlines(keepends=True)


games = json.load(open(os.path.join(good, "run_manifest.json")))["totals"]["games_executed"]
MAN = lambda o: os.path.join(o, "run_manifest.json")
cases = []
def case(name, expect, *extra, base=None):
    """expect = check id that must FAIL, or None = the change is allowed and the run must still pass."""
    def deco(fn):
        cases.append((name, expect, fn, extra, base)); return fn
    return deco


def edit_zip(path, fn):
    lines = read_lines(path)
    out = [json.dumps(r) + "\n" for r in (fn(json.loads(l)) for l in lines) if r is not None]
    rezip(path, os.path.basename(path)[:-4], out)


# ---- carried over from v1.2 (25 cases)
@case("second copy of a file, named with (1)", "F3")
def _(o): shutil.copy(os.path.join(o, "REPORT.md"), os.path.join(o, "REPORT (1).md"))

@case("missing file", "F2")
def _(o): os.remove(os.path.join(o, "D09_limitations.md"))

@case("subfolder", "F1")
def _(o): os.mkdir(os.path.join(o, "extra"))

@case("tar archive present", "F3")
def _(o): open(os.path.join(o, "data.tar.gz"), "wb").write(b"x")

@case("zip with two members", "Z2")
def _(o):
    p = os.path.join(o, "per_game_D07.jsonl.zip"); lines = read_lines(p)
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("per_game_D07.jsonl", "".join(lines)); zf.writestr("notes.txt", "x")

@case("zip member inside a folder", "Z2")
def _(o):
    p = os.path.join(o, "per_game_D07.jsonl.zip"); lines = read_lines(p)
    rezip(p, "out/per_game_D07.jsonl", lines)

@case("truncated zip", "Z1")
def _(o):
    p = os.path.join(o, "events_D07.jsonl.zip"); b = open(p, "rb").read(); open(p, "wb").write(b[: len(b) // 2])

@case("NaN in summary.json", "J3")
def _(o):
    p = os.path.join(o, "summary.json"); s = open(p).read().replace('"flags": []', '"flags": NaN'); open(p, "w").write(s)

@case("ledger game count off by one", "P2")
def _(o): edit_json(MAN(o), lambda d: d["simulation_ledger"][2].__setitem__("games", 999))

@case("ledger has an extra key", "M2")
def _(o): edit_json(MAN(o), lambda d: d["simulation_ledger"][0].__setitem__("events_log", None))

@case("non-enum purpose in ledger", "M3")
def _(o): edit_json(MAN(o), lambda d: d["simulation_ledger"][0].__setitem__("purpose", "D8_variant"))

@case("condition leaked into manifest", "M1")
def _(o): edit_json(MAN(o), lambda d: d["run"].__setitem__("condition", "SINGLE"))

@case("file changed after manifest (hash)", "M10")
def _(o): open(os.path.join(o, "D05_playtime.md"), "a").write("late edit\n")

@case("engine file missing", "M5")
def _(o): os.remove(os.path.join(o, "D02_engine_v2.py"))

@case("headline median wrong", "H4")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["playtime"][2]["play_min"]["typical"].__setitem__("median", 99))

@case("headline seat share wrong", "H4")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["outcome"][0]["win_share_by_seat"][0].__setitem__("share", 0.9))

@case("headline extra key", "H1")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("my_extra", 1))

@case("D8 score diff wrong", "H7")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["d8_arms"][0]["score_diff"].__setitem__("mean", 5.0))

@case("significant flag contradicts CI", "H7")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["d8_arms"][1].__setitem__("significant", not d["d8_arms"][1]["significant"]))

@case("six designer questions", "H8")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("designer_questions", [dict(d["designer_questions"][0], rank=i) for i in range(1, 7)]))

@case("bad end_condition in records", "P1")
def _(o):
    p = os.path.join(o, "per_game_other.jsonl.zip"); lines = read_lines(p)
    lines = [l.replace('"round_limit"', '"round_deck_empty"') for l in lines]; rezip(p, "per_game_other.jsonl", lines)

@case("events missing for a D5 game", "E3")
def _(o):
    p = os.path.join(o, "events_D05.jsonl.zip"); lines = read_lines(p)
    first = json.loads(lines[0])["game"]
    rezip(p, "events_D05.jsonl", [l for l in lines if json.loads(l)["game"] != first])

@case("D8 arm missing one seed", "S1")
def _(o):
    p = os.path.join(o, "per_game_D08.jsonl.zip"); lines = read_lines(p)
    lines = [l for l in lines if not ('"S2"' in l and '"seed": 600400' in l)]
    rezip(p, "per_game_D08.jsonl", lines)

@case("report over 1,200 words", "T4")
def _(o): open(os.path.join(o, "REPORT.md"), "w").write("w " * 1300)

@case("RUNLOG game count wrong", "L1", "--runlog", runlog(1))
def _(o): pass

# ---- new in v1.3
@case("d1_source missing", "M1c")
def _(o): edit_json(MAN(o), lambda d: d["run"].pop("d1_source"))

@case("d1_source not an allowed value", "M1c")
def _(o): edit_json(MAN(o), lambda d: d["run"].__setitem__("d1_source", "upstream"))

@case("extraction path without upstream files", "M1c")
def _(o): edit_json(MAN(o), lambda d: (d["run"].__setitem__("d1_source", "extraction"), d["run"].__setitem__("upstream_files", [])))

@case("raw path with empty game material", "M1b")
def _(o): edit_json(MAN(o), lambda d: (d["run"].__setitem__("d1_source", "raw"), d["run"].__setitem__("upstream_files", []),
                                        d["run"].__setitem__("game_material_files", [])))

@case("01 file listed as game material", "M1b")
def _(o): edit_json(MAN(o), lambda d: d["run"].__setitem__("game_material_files", ["01_rules.txt", "preview.webp"]))

@case("upper-case name outside readings/strategies", "M7")
def _(o): edit_json(MAN(o), lambda d: d["vocabulary"]["roles"].__setitem__("Role_A", "item"))

@case("id-style key in a category without the exemption", "M7")
def _(o): edit_json(MAN(o), lambda d: d["vocabulary"]["roles"].__setitem__("I3", "not a role"))

@case("malformed reading id", "M7")
def _(o): edit_json(MAN(o), lambda d: d["vocabulary"]["readings"].__setitem__("R-i3a", "lower-case i"))

@case("RUNLOG reports an undelivered file", "L3", "--runlog", runlog(None, "events_D08.jsonl.zip"))
def _(o): pass

@case("RUNLOG without files_failed", "L3", "--runlog", runlog(None).replace(" files_failed=none", ""))
def _(o): pass

# ---- new in v1.4
@case("D11 missing", "F2")
def _(o): os.remove(os.path.join(o, "D11_data_needed.md"))

@case("duration table missing", "F2")
def _(o): os.remove(os.path.join(o, "D03_duration_table.json"))

@case("PDF added to out (client README)", "F3")
def _(o): open(os.path.join(o, "README.pdf"), "wb").write(b"%PDF")

@case("duration row with unknown category", "D1")
def _(o): edit_json(os.path.join(o, "D03_duration_table.json"), lambda d: d["rows"][1].__setitem__("category", "walking"))

@case("headline duration value differs from table", "D2")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["duration_table"][1].__setitem__("typical_s", 11))

@case("timings summary lists a category as provided", "D3")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["timings"].__setitem__("categories_provided", ["move"]))

@case("events without dur", "D4")
def _(o):
    def f(r):
        r.pop("dur", None); return r
    edit_zip(os.path.join(o, "events_D05.jsonl.zip"), f)

@case("play_min not reproducible from events", "D4")
def _(o):
    def f(r):
        if r["game_id"] == "D5/v2/4p/540001":
            r["time"]["play_min"]["typical"] += 1.0
        return r
    edit_zip(os.path.join(o, "per_game_D05.jsonl.zip"), f)

@case("duplicate game_id in a main batch", "P1")
def _(o):
    p = os.path.join(o, "per_game_D07.jsonl.zip"); lines = read_lines(p); rezip(p, "per_game_D07.jsonl", lines + lines[:1])

@case("repeated test ids in per_game_other are allowed", None, "--skip-events")
def _(o):
    p = os.path.join(o, "per_game_other.jsonl.zip"); lines = read_lines(p); rezip(p, "per_game_other.jsonl", lines + lines)
    def f(d):
        d["simulation_ledger"][0]["games"] *= 2; d["totals"]["games_executed"] += 20; d["totals"]["games_new"] += 20
        import hashlib
        for x in d["files"]:
            if x["name"] == "per_game_other.jsonl.zip":
                b = open(p, "rb").read(); x.update(bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), records=len(lines) * 2)
    edit_json(MAN(o), f)
    edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("games_executed", d["games_executed"] + 20))
    b = open(os.path.join(o, "headline.json"), "rb").read()
    def g(d):
        import hashlib
        for x in d["files"]:
            if x["name"] == "headline.json":
                x.update(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    edit_json(MAN(o), g)

@case("test batch seeded from 0 is allowed", None)
def _(o):
    p = os.path.join(o, "per_game_other.jsonl.zip")
    def f(r):
        r["seed"] -= 1; r["game_id"] = f"{r['game_id'].rsplit('/', 1)[0]}/{r['seed']}"; return r
    edit_zip(p, f)
    def g(d):
        import hashlib
        d["simulation_ledger"][0].update(seed_from=0, seed_to=19)
        for x in d["files"]:
            if x["name"] == "per_game_other.jsonl.zip":
                b = open(p, "rb").read(); x.update(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    edit_json(MAN(o), g)

@case("ledger claims more test games than recorded", "P2")
def _(o): edit_json(MAN(o), lambda d: d["simulation_ledger"][0].__setitem__("games", 25))

@case("D8 arm on an engine without its own baseline", "S1")
def _(o):
    def f(r):
        if r.get("arm_id") == "S2":
            r["engine_version"] = "v1"; r["game_id"] = r["game_id"].replace("/v2/", "/v1/")
        return r
    edit_zip(os.path.join(o, "per_game_D08.jsonl.zip"), f)

@case("outcome.mode missing in records", "P1")
def _(o):
    def f(r):
        r["outcome"].pop("mode"); return r
    edit_zip(os.path.join(o, "per_game_D04.jsonl.zip"), f)

@case("headline schema still v1", "H1b")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("schema", "headline_v1"))

@case("four focus items", "H9")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("focus_items", d["focus_items"] * 4))

@case("focus spread wrong", "H9")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["focus_items"][0]["by_player_count"][0].__setitem__("spread", 0.9))

@case("focus metric does not fit the mode", "H9")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["focus_items"][0].__setitem__("outcome_metric", "mean_score"))


@case("game material left inside a zip", "M1b")
def _(o): edit_json(MAN(o), lambda d: d["run"].__setitem__("game_material_files", ["Bestanden.zip", "Bestanden.zip/rules.pdf"]))

@case("unknown 01 user input", "M1c")
def _(o): edit_json(MAN(o), lambda d: d["run"].__setitem__("user_input_files", ["01_notes.txt"]))

@case("cooperative: team win but no winner seats", "P1", base="coop")
def _(o):
    def f(r):
        if r["outcome"]["team_result"] == "win":
            r["outcome"]["winner_seats"] = []
        return r
    edit_zip(os.path.join(o, "per_game_D04.jsonl.zip"), f)

@case("cooperative: seat win shares reported", "H4", base="coop")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["outcome"][0].__setitem__("win_share_by_seat", [{"seat": 1, "share": 0.3}]))

@case("cooperative: team success wrong", "H4", base="coop")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["outcome"][1]["team_success_share"].__setitem__("share", 0.99))

# ---- player counts and targets from the rules
def move_to_4p(r):
    r["player_count"] = 4; r["game_id"] = r["game_id"].replace("/7p/", "/4p/")
    return r

@case("D4 batch not at the largest player count", "S1")
def _(o): edit_zip(os.path.join(o, "per_game_D04.jsonl.zip"), move_to_4p)

@case("D7 rerun not at the largest player count", "S1")
def _(o): edit_zip(os.path.join(o, "per_game_D07.jsonl.zip"), move_to_4p)

@case("no tolerance: verdict given", "H4", base="no_tolerance")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["playtime"][0].__setitem__("verdict", "on_target"))

@case("no tolerance: tolerance share given", "H4", base="no_tolerance")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["playtime"][0]["p_play_within_tolerance"].__setitem__("typical", 0.5))

@case("no tolerance: share over target missing", "H4", base="no_tolerance")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["playtime"][0]["p_play_exceeds_target"].__setitem__("typical", None))

@case("no target: share over target given", "H4", base="no_target")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["playtime"][0]["p_play_exceeds_target"].__setitem__("typical", 0.5))

@case("no target: config targets from the 00g template", None, "--skip-events", base="no_target")
def _(o):
    tpl = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "system", "00g_template_run_manifest.json")))
    edit_json(MAN(o), lambda d: d["config"].update({k: tpl["config"][k] for k in ("target_min", "tolerance_pct")}))


# ---- v1.5 (contract v2.4)
def rehash(o):
    """Recompute the manifest's file list after an allowed edit, as a run would (contract §6)."""
    def f(d):
        for e in d["files"]:
            p = os.path.join(o, e["name"])
            e["bytes"] = os.path.getsize(p)
            e["sha256"] = hashlib.sha256(open(p, "rb").read()).hexdigest()
            if e["name"].endswith(".jsonl.zip"):
                e["records"] = len(read_lines(p))
    edit_json(MAN(o), f)

@case("B0 declared as a strategy and listed in summary.json", None)
def _(o):
    edit_json(MAN(o), lambda d: d["vocabulary"]["strategies"].__setitem__("B0", "baseline"))
    edit_json(os.path.join(o, "summary.json"), lambda d: d["strategies"].append({"id": "B0"}))
    rehash(o)

@case("names starting with a digit", None)
def _(o): edit_json(MAN(o), lambda d: d["vocabulary"]["cards"].update({"1a": "card 1a", "6_sided_dice": "a die"}))

@case("name starting with an underscore", "M7")
def _(o): edit_json(MAN(o), lambda d: d["vocabulary"]["cards"].__setitem__("_1a", "card 1a"))

@case("B0 as a D8 arm in the headline", "H7")
def _(o): edit_json(os.path.join(o, "headline.json"), lambda d: d["d8_arms"].append(dict(d["d8_arms"][0], arm_id="B0")))

def arm_form_test_id(arm):
    def f(r):
        if r["purpose"] == "test":
            r["game_id"] = f"test/{r['engine_version']}/{arm}/{r['seed']}"
        return r
    return f

@case("test games of an arm named in the D8 form", None, "--skip-events")
def _(o):
    edit_zip(os.path.join(o, "per_game_other.jsonl.zip"), arm_form_test_id("S1")); rehash(o)

@case("test game id with a made-up middle part", "P1", "--skip-events")
def _(o):
    edit_zip(os.path.join(o, "per_game_other.jsonl.zip"), arm_form_test_id("X9")); rehash(o)

def add_superseded_d5(o, use_old_in_headline=False):
    """A D5 batch at the top player count run first on v1 and again on v2 (the fake run's own)."""
    p = os.path.join(o, "per_game_D05.jsonl.zip")
    recs = [json.loads(l) for l in read_lines(p)]
    top = max(r["player_count"] for r in recs)
    old = []
    for r in recs:
        if r["player_count"] == top:
            c = json.loads(json.dumps(r)); c["engine_version"] = "v1"
            c["game_id"] = c["game_id"].replace("/v2/", "/v1/"); old.append(c)
    rezip(p, "per_game_D05.jsonl", [json.dumps(r) + "\n" for r in old + recs])
    def f(d):
        e = next(x for x in d["simulation_ledger"] if x["purpose"] == "D5" and x["player_count"] == top)
        d["simulation_ledger"].append(dict(e, engine_version="v1", note="first D5 batch, superseded by v2"))
        d["totals"]["games_executed"] += len(old); d["totals"]["games_new"] += len(old)
    edit_json(MAN(o), f)
    edit_json(os.path.join(o, "headline.json"), lambda d: d.__setitem__("games_executed", d["games_executed"] + len(old)))
    rehash(o)

@case("D5 batch run again on a newer engine (superseded batch kept)", None, "--skip-events")
def _(o): add_superseded_d5(o)

@case("D5 batch duplicated on the same engine", "P1", "--skip-events")
def _(o):
    p = os.path.join(o, "per_game_D05.jsonl.zip"); lines = read_lines(p)
    rezip(p, "per_game_D05.jsonl", lines + lines[:5]); rehash(o)

def no_scores(o, keep_score_ci=False):
    """The same run as a game without scores: D8 scores null, arms compared on win share."""
    def f(r):
        for pl in r["players"]:
            pl["score"] = None
        return r
    edit_zip(os.path.join(o, "per_game_D08.jsonl.zip"), f)
    def arms(lst):
        for a in lst:
            if not keep_score_ci:
                a["score_diff"] = {"mean": None, "ci95": [None, None]}
            w = (a.get("win_diff_pp") or {}).get("ci95")
            a["significant"] = (not (w[0] <= 0 <= w[1])) if a["arm_kind"] == "strategy" and w else None
    edit_json(os.path.join(o, "headline.json"), lambda d: arms(d["d8_arms"]))
    edit_json(os.path.join(o, "summary.json"), lambda d: arms([s for s in d["strategies"] if s.get("arm_kind")]))
    rehash(o)

@case("game without scores, arms compared on win share", None, "--skip-events")
def _(o): no_scores(o)

@case("game without scores, score_diff still filled in", "H7", "--skip-events")
def _(o): no_scores(o, keep_score_ci=True)

def headline_edit(f):
    def g(o):
        edit_json(os.path.join(o, "headline.json"), f); rehash(o)
    return g

def bare_null_score_diff(o):
    no_scores(o)
    edit_json(os.path.join(o, "headline.json"), lambda d: [a.__setitem__("score_diff", None) for a in d["d8_arms"]])
    rehash(o)

@case("game without scores, score_diff written as a bare null", "H0", "--skip-events")
def _(o): bare_null_score_diff(o)

case("headline share object written as a bare null", "H0", "--skip-events")(
    headline_edit(lambda d: d["playtime"][0].__setitem__("p_play_exceeds_target", None)))
case("headline list written as null", "H0", "--skip-events")(
    headline_edit(lambda d: d.__setitem__("untested", None)))
case("headline text field written as null", "H0", "--skip-events")(
    headline_edit(lambda d: d.__setitem__("game", None)))
case("headline field left out of a D8 arm", "H0", "--skip-events")(
    headline_edit(lambda d: d["d8_arms"][0].pop("engine_version")))
case("D8 arm_id written as null (the check reports, never crashes)", "H0", "--skip-events")(
    headline_edit(lambda d: d["d8_arms"][0].__setitem__("arm_id", None)))
case("interval ci95 written as null", None, "--skip-events")(
    headline_edit(lambda d: d["outcome"][0].__setitem__("team_success_share", {"share": None, "ci95": None})))

# #161 review, round 3: target shapes the backend can't read, and manifest values the check stopped on
case("headline targets written as null", "H0", "--skip-events")(
    headline_edit(lambda d: d.__setitem__("targets", None)))
case("headline targets.basis written as null", "H0", "--skip-events")(
    headline_edit(lambda d: d["targets"].__setitem__("basis", None)))
case("headline min_by_player_count left out", "H0", "--skip-events")(
    headline_edit(lambda d: d["targets"].pop("min_by_player_count")))
case("headline verdict key left out", "H0", "--skip-events")(
    headline_edit(lambda d: d["playtime"][0].pop("verdict")))
case("headline p_play_below_tolerance key left out", "H0", "--skip-events")(
    headline_edit(lambda d: d["playtime"][0].pop("p_play_below_tolerance")))

def first_pc_as_text(o):
    def f(d, pcs):
        pcs[0] = str(pcs[0])
    edit_json(MAN(o), lambda d: f(d, d["config"]["player_counts"]))
    headline_edit(lambda d: f(d, d["player_counts"]))(o)

@case("player count written as text (the check reports, never crashes)", "S1", "--skip-events")
def _(o): first_pc_as_text(o)

def target_as_range(o):
    def f(tm):
        k = sorted(tm)[-1]; tm[k] = "30-60"
    edit_json(MAN(o), lambda d: f(d["config"]["target_min"]))
    headline_edit(lambda d: f(d["targets"]["min_by_player_count"]))(o)

@case("target written as a range, no tolerance (the check reports, never crashes)", "H2", "--skip-events", base="no_tolerance")
def _(o): target_as_range(o)

def session_basis(o):
    edit_json(MAN(o), lambda d: d["config"].__setitem__("target_basis", "session"))
    headline_edit(lambda d: d["targets"].__setitem__("basis", "session"))(o)

@case("target compared with session time", "H2", "--skip-events")
def _(o): session_basis(o)

# Past Python's int-string limit of 4,300 digits: the check reports, never crashes.
@case("engine version of 4,301 digits in a record", "P2", "--skip-events")
def _(o):
    long_version = "v" + "9" * 4301
    def f(r):
        if r["game_id"] == "D5/v2/4p/540001":
            r["game_id"] = f"D5/{long_version}/4p/540001"
            r["engine_version"] = long_version
        return r
    edit_zip(os.path.join(o, "per_game_D05.jsonl.zip"), f)

# 5,000 digits where a run writes a number as text: the check's digit bounds refuse it, so it
# never reaches int() and the item fails instead of the check crashing.
LONG = "9" * 5000

@case("engine version of 5,000 digits in the manifest", "M5", "--skip-events")
def _(o): edit_json(MAN(o), lambda d: d["engine_versions"].append({"id": "v" + LONG, "change_note": "long"}))

def seed_in_game_id(o, seed_as_number):
    p = os.path.join(o, "per_game_D05.jsonl.zip")
    lines = read_lines(p)
    i = next(n for n, l in enumerate(lines) if '"D5/v2/4p/540001"' in l)
    lines[i] = lines[i].replace('"D5/v2/4p/540001"', f'"D5/v2/4p/{LONG}"')
    if seed_as_number:
        lines[i] = lines[i].replace('"seed": 540001', f'"seed": {LONG}')
    rezip(p, "per_game_D05.jsonl", lines)

@case("seed of 5,000 digits in a game_id", "P1", "--skip-events")
def _(o): seed_in_game_id(o, False)

@case("seed of 5,000 digits in a game_id and as a JSON number", "Z5", "--skip-events")
def _(o): seed_in_game_id(o, True)

@case("RUNLOG games_simulated of 5,000 digits", "L1", "--skip-events", "--runlog", runlog(LONG))
def _(o): pass

@case("ledger games whose sum has more than 4,300 digits", "M3", "--skip-events")
def _(o):
    def f(d):
        for e in d["simulation_ledger"][:2]:
            e["games"] = int("9" * 4300)
    edit_json(MAN(o), f)

@case("event with a number of 5,000 digits", "D4")
def _(o):
    p = os.path.join(o, "events_D05.jsonl.zip")
    lines = read_lines(p)
    lines[0] = lines[0].rstrip()[:-1] + f', "n": {LONG}}}\n'
    rezip(p, "events_D05.jsonl", lines)


tmp = tempfile.mkdtemp()
ok_all = True
# positive controls: the untouched runs with a correct RUNLOG must pass
for label, src in (("competitive", good), ("cooperative", good_coop), ("no tolerance", good_no_tol), ("no target", good_no_target)):
    d = os.path.join(tmp, "control_" + label.replace(" ", "_"), "out"); shutil.copytree(src, d)
    g_ = json.load(open(os.path.join(src, "run_manifest.json")))["totals"]["games_executed"]
    rc, items, rep = run(d, "--runlog", runlog(g_))
    fails = sorted({i for i, l in items if l == "FAIL"})
    print(f"{'PASSED' if rc == 0 and not fails else 'BROKEN'}  control ({label}, correct RUNLOG)  exit={rc} fails={fails}")
    ok_all &= rc == 0 and not fails
for name, expect, fn, extra, base in cases:
    extra = tuple(x.replace("games_simulated=None", f"games_simulated={games}") for x in extra)
    d = os.path.join(tmp, name.replace(" ", "_").replace(",", "").replace("/", "_").replace(":", ""), "out")
    shutil.copytree(BASES[base], d)
    fn(d)
    rc, items, rep = run(d, *extra)
    if expect is None:
        fails = sorted({i for i, l in items if l == "FAIL"})
        status = "allowed" if rc == 0 and not fails else "MISSED"
        ok_all &= status == "allowed"
        print(f"{status:7} {name:52} expected PASS exit={rc} fails={fails}")
        continue
    hit = (expect, "FAIL") in items or (expect == "M1" and ("M1", "WARN") in items)
    good_rc = rc == 1 or (expect == "M1" and rc == 0)
    status = "caught" if hit and good_rc else "MISSED"
    ok_all &= status == "caught"
    fails = sorted({i for i, l in items if l == "FAIL"})
    print(f"{status:7} {name:52} expected {expect:4} exit={rc} fails={fails}")
print(f"\n{len(cases)} breakages. " + ("ALL CAUGHT" if ok_all else "SOME MISSED"))
sys.exit(0 if ok_all else 1)
