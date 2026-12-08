"""runfolder.py: find the run folder and the files in it, so no command needs a path.

Layout this assumes (the kit folder sits next to the runs folder, or you pass --runs):
    tokens/
      v5.3/tools/<this file>
      runs/<run>/...         <- one folder per run

A run's outputs are found in <run>/analysis/out (a backend run folder), <run>/out, <run>/_check/out
(runs checked with kit v5.2), or <run> itself. Shared by playtime_recompute.py and import_sqlite.py.
Standard library only.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)                                   # the kit folder
CHECK_DIR = "_check"                                          # where the kit's tools write, inside the run folder


def runs_dir(override=None):
    """The folder that holds one folder per run."""
    if override:
        return os.path.abspath(override)
    for cand in (os.path.join(KIT, "..", "runs"), os.path.join(KIT, "..", "..", "runs"), os.path.join(KIT, "runs")):
        if os.path.isdir(cand):
            return os.path.abspath(cand)
    sys.exit(f"No 'runs' folder found next to {KIT}. Pass --runs <folder> once, or move the kit folder next to 'runs'.")


def newest_file_time(folder):
    t = 0.0
    for name in os.listdir(folder):
        p = os.path.join(folder, name)
        if name != CHECK_DIR and os.path.isfile(p):
            t = max(t, os.path.getmtime(p))
    return t


def find_run(arg=None, runs=None):
    """arg: nothing (newest run), a full path, a folder name, a run number (14) or part of a name."""
    if arg and os.path.isdir(arg):
        return os.path.abspath(arg)
    base = runs_dir(runs)
    folders = [os.path.join(base, d) for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
    if not folders:
        sys.exit(f"No run folders in {base}.")
    if not arg:
        return max(folders, key=newest_file_time)
    a = str(arg).lower()
    if a.isdigit():
        hits = [f for f in folders if re.match(rf"run0*{a}(\D|$)", os.path.basename(f).lower())]
    else:
        hits = [f for f in folders if os.path.basename(f).lower() == a] or \
               [f for f in folders if a in os.path.basename(f).lower()]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(sorted(os.path.basename(f) for f in hits)) or "none"
    sys.exit(f"'{arg}' matches {len(hits)} run folders in {base} ({names}). Give more of the name.")


def check_out(run):
    """The folder holding the run's outputs (the one with REPORT.md)."""
    for cand in (os.path.join(run, "analysis", "out"), os.path.join(run, "out"), os.path.join(run, CHECK_DIR, "out"), run):
        if os.path.isfile(os.path.join(cand, "REPORT.md")):
            return cand
    return os.path.join(run, "analysis", "out")


def check_json(run):
    """The output check's result for the run (check.json), or None."""
    for cand in (os.path.join(run, "analysis", "check.json"), os.path.join(run, "check.json"),
                 os.path.join(run, CHECK_DIR, "check.json")):
        if os.path.isfile(cand):
            return cand
    return None
