"""check_outputs.py: runs the output check, system/00i_check_outputs.py, which is the one source.

Kept so the backend, the tests and the launchers call the same path as before:
    python3 tools/check_outputs.py FOLDER [--runlog "RUNLOG: ..."] [--json FILE] [--skip-events]
Imported as a module, it exposes the check's names.
"""
import os
import runpy
import sys

SOURCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "system", "00i_check_outputs.py")

if __name__ == "__main__":
    sys.argv[0] = SOURCE
    runpy.run_path(SOURCE, run_name="__main__")
else:
    globals().update({k: v for k, v in runpy.run_path(SOURCE, run_name="check_outputs").items()
                      if not k.startswith("__")})
