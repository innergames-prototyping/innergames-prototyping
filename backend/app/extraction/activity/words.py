"""The script's commands and output in plain words."""

import re
import shlex
from functools import lru_cache

COMMANDS = {
    "render": "Turns every page into an image",
    "inventory": "Checks its list of pieces against the files",
    "stitch": "Joins pages into one picture",
    "lines": "Finds the cut lines on a page",
    "crop": "Cuts out every piece",
    "group": "Puts identical pieces together",
    "orient": "Checks which way up each piece is",
    "preview": "Draws the outlines on the pages",
    "read": "Sends every design and rules block to the readers",
    "rules": "Has changed rules blocks read again",
    "check": "Checks what the readers found",
    "assemble": "Writes the list of pieces and the rules text",
    "audit": "Has the rules checked page by page",
    "export": "Writes components.json",
    "cost": "Adds up what the readers cost",
}
SEPARATORS = re.compile(r"[;&|()\n]|[^\s;&|()]+")
SCRIPT = re.compile(r"^(?:.*/)?extract\.py$|^\$\{?\w+\}?$")
"""The script by its name, or by a shell variable: sessions often keep its path in one."""
RESULTS = (
    (re.compile(r" page \d+: \d+x\d+ px at "), "{count} pages are images now"),
    (re.compile(r"^(\d+) items, "), "{1} pieces cut out"),
    (re.compile(r"^(\d+) items -> (\d+) designs"), "{1} pieces are {2} different designs"),
    (re.compile(r"^inventory: (\d+) types of piece, (\d+) pieces"), "The files list {2} pieces"),
    (re.compile(r"^All designs read upright"), "Every piece is upright"),
    (re.compile(r"^reading with (\d+) parallel readers"), "{1} readers at a time"),
    (re.compile(r"^designs: (\d+), settled: (\d+)"), "{2} of {1} designs settled"),
    (re.compile(r"^(\d+) regions transcribed"), "{1} rules blocks transcribed"),
    (
        re.compile(r"^(CONFLICT|TEXT UNCERTAIN|SPELLING|CHECK|SECOND OPINION) "),
        "{count} to look at",
    ),
    (re.compile(r"^wrote .*components\.json"), "Wrote the list of pieces and the rules text"),
    (re.compile(r"^total: \$(\d+\.\d+)"), "The readers cost ${1}"),
)


def commands(command: str) -> list[str]:
    """The script's commands in a shell command, in order."""
    return list(_commands(command))


@lru_cache(maxsize=4096)
def _commands(command: str) -> tuple[str, ...]:
    try:
        words = shlex.split(command, posix=True)
    except ValueError:
        words = SEPARATORS.findall(command)
    found = [
        _command_after(words[i + 1 : i + 8]) for i, word in enumerate(words) if SCRIPT.match(word)
    ]
    return tuple(command for command in found if command)


def _command_after(words: list[str]) -> str | None:
    """The command after the script's options: `--work . check` gives `check`."""
    takes_value = False
    for word in words:
        if word in COMMANDS:
            return word
        if not word.startswith("-") and not takes_value:
            return None
        takes_value = word.startswith("--") and "=" not in word
    return None


def doing(found: list[str]) -> str:
    """What the commands do, as one sentence."""
    said = list(dict.fromkeys(COMMANDS[command] for command in found))
    return ", then ".join([said[0], *(line[0].lower() + line[1:] for line in said[1:])])


def outcome(output: str) -> str:
    """What came out, from the lines of the script's output this version knows."""
    lines = output.splitlines()
    said = []
    for pattern, words in RESULTS:
        matched = [match for line in lines if (match := pattern.search(line))]
        if not matched:
            continue
        groups = matched[-1].groups()
        said.append(words.format(None, *groups, count=len(matched)))
    return "; ".join(said)
