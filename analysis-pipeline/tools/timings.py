"""timings.py: play time from event logs and a duration table (output contract v2.4, section 7).

The code lives in system/00i_check_outputs.py, the one source; this module exposes it for
playtime_recompute.py and import_sqlite.py.
"""
import os
import runpy

_SOURCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "system", "00i_check_outputs.py")
globals().update(vars(runpy.run_path(_SOURCE, run_name="check_outputs")["T"]))
