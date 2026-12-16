"""How the activity finds the script's commands in a shell command, and the time left."""

from datetime import UTC, datetime

import pytest

from app.extraction.activity.time_left import Progress, time_left
from app.extraction.activity.words import commands, outcome

SCRIPT = ".claude/skills/extract-game-components/extract.py"


@pytest.mark.parametrize(
    "command, found",
    [
        (f"{SCRIPT} render a.pdf", ["render"]),
        (f"X={SCRIPT}; $X crop 2>&1 | tail -3; timeout 590 $X read", ["crop", "read"]),
        (f'E={SCRIPT} && "$E" check && ${{E}} assemble && $E cost', ["check", "assemble", "cost"]),
        (f"cd work/.. && python3 {SCRIPT} --work . check", ["check"]),
        (f"{SCRIPT} read --designs d001 > /dev/null", ["read"]),
        ("grep -n read work/notes.md", []),
        ("echo $HOME", []),
        (f"{SCRIPT} 'unclosed", []),
    ],
)
def test_the_scripts_commands_are_found_also_through_a_variable(command, found):
    assert commands(command) == found


def test_the_output_says_what_came_out_in_plain_words():
    output = "3 items, 1 with text in the PDF's text layer\n3 items -> 2 designs, 1 back groups"

    assert outcome(output) == "3 pieces cut out; 3 pieces are 2 different designs"
    assert outcome("some line this version does not know") == ""


NOW = datetime(2026, 12, 1, 9, 20, tzinfo=UTC)


def test_while_reading_the_time_left_follows_the_readers_pace():
    progress = Progress(
        round=3, in_round_min=4, designs=40, regions=20, reads_done=50, reading_min=4
    )

    left = time_left(progress, NOW)

    assert left.basis.startswith("The readers' pace so far (50 of 100 reads in 4 min)")
    assert 3.2 <= left.low_min < left.high_min
    assert left.ready_from < left.ready_to


def test_a_round_that_takes_longer_than_usual_says_so():
    progress = Progress(
        round=1, in_round_min=30, designs=0, regions=0, reads_done=0, reading_min=None
    )

    left = time_left(progress, NOW)

    assert left.is_over
    assert left.low_min > 0
