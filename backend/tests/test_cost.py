import os

import pytest

from app.run.cost import CostSum
from app.workspace import Workspace, save_json


def test_total_counts_every_call_of_the_skill_session_and_the_proposal(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "reads" / "d001" / "00.json", {"cost_usd": 0.01})
    save_json(work / "orient" / "d001" / "00.json", {"cost_usd": 0.02})
    save_json(work / "rules" / "reads" / "aa.read0.json", {"cost_usd": 0.04})
    save_json(work / "calls" / "audit" / "p1.json", {"cost_usd": 0.08})
    save_json(work / "calls" / "second" / "d001.json", {"cost_usd": 0.16})
    save_json(ws.work / "proposal.json", {"cost_usd": 0.32})
    assert abs(CostSum().total(ws) - 0.63) < 1e-9


def test_total_is_unknown_while_extract_py_is_still_writing_a_file(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "reads" / "d001" / "00.json", {"cost_usd": 0.01})
    (work / "reads" / "d001" / "01.json").write_text('{"cost_usd": 0.0')
    assert CostSum().total(ws) is None


def test_total_is_unknown_when_a_call_does_not_say_what_it_cost(ws: Workspace):
    save_json(ws.skill / "work" / "reads" / "d001" / "00.json", {"text": "Kanskaart"})
    assert CostSum().total(ws) is None


def test_total_of_an_empty_run_is_zero(ws: Workspace):
    assert CostSum().total(ws) == 0


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a file without read permission")
def test_a_later_total_does_not_read_the_files_that_did_not_change(ws: Workspace):
    call = ws.skill / "work" / "reads" / "d001" / "00.json"
    save_json(call, {"cost_usd": 0.01})
    save_json(ws.work / "proposal.json", {"cost_usd": 0.32})
    costs = CostSum()
    assert abs(costs.total(ws) - 0.33) < 1e-9
    call.chmod(0)
    (ws.work / "proposal.json").chmod(0)
    try:
        assert abs(costs.total(ws) - 0.33) < 1e-9
    finally:
        call.chmod(0o644)
        (ws.work / "proposal.json").chmod(0o644)


def test_a_later_total_reads_a_file_that_was_written_again(ws: Workspace):
    call = ws.skill / "work" / "reads" / "d001" / "00.json"
    (call.parent).mkdir(parents=True)
    call.write_text('{"text": "Kanskaart"}')
    costs = CostSum()
    assert costs.total(ws) is None
    save_json(call, {"text": "Kanskaart", "cost_usd": 0.01})
    assert costs.total(ws) == 0.01
    save_json(call, {"text": "Kanskaart", "cost_usd": 0.02})
    stat = call.stat()
    os.utime(call, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    assert costs.total(ws) == 0.02
