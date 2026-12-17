from app.extraction.cost import total_cost
from app.extraction.workspace import Workspace, save_json


def test_total_cost_counts_every_call_of_the_skill_session_and_the_proposal(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "reads" / "d001" / "00.json", {"cost_usd": 0.01})
    save_json(work / "orient" / "d001" / "00.json", {"cost_usd": 0.02})
    save_json(work / "rules" / "reads" / "aa.read0.json", {"cost_usd": 0.04})
    save_json(work / "calls" / "audit" / "p1.json", {"cost_usd": 0.08})
    save_json(work / "calls" / "second" / "d001.json", {"cost_usd": 0.16})
    save_json(ws.work / "proposal.json", {"cost_usd": 0.32})
    assert abs(total_cost(ws) - 0.63) < 1e-9


def test_total_cost_is_unknown_while_extract_py_is_still_writing_a_file(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "reads" / "d001" / "00.json", {"cost_usd": 0.01})
    (work / "reads" / "d001" / "01.json").write_text('{"cost_usd": 0.0')
    assert total_cost(ws) is None


def test_total_cost_is_unknown_when_a_call_does_not_say_what_it_cost(ws: Workspace):
    save_json(ws.skill / "work" / "reads" / "d001" / "00.json", {"text": "Event card"})
    assert total_cost(ws) is None


def test_total_cost_of_an_empty_run_is_zero(ws: Workspace):
    assert total_cost(ws) == 0
