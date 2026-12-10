#!/usr/bin/env python3
"""Validates commit messages against the Conventional Commits rules in AGENTS.md."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

ALLOWED_TYPES = "feat|fix|docs|refactor|test|chore|build|ci|perf|style"
SUBJECT_RE = re.compile(
    rf"^(?:{ALLOWED_TYPES})(?:\([a-z0-9][a-z0-9._/-]*\))?(?P<breaking>!)?:\x20(?P<desc>[a-z0-9].*)$"
)
ATTRIBUTION_RE = re.compile(
    r"^\W*(?:(?:co-authored-by|claude-session):"
    r"|(?:generated (?:with|by|using)|written by|(?:generated|assisted)-by:) "
    r"\[?(?:claude|codex|chatgpt|copilot|gemini|cursor)\b)",
    re.IGNORECASE | re.MULTILINE,
)
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:\s+\S", re.MULTILINE)
MAX_SUBJECT_LENGTH = 72


def validate_message(message: str) -> list[str]:
    lines = message.rstrip("\r\n").splitlines()
    if not lines or not lines[0]:
        return ["commit message is empty"]

    subject = lines[0]
    body = "\n".join(lines[1:])
    errors: list[str] = []

    match = SUBJECT_RE.match(subject)
    if match is None:
        errors.append(
            "subject does not match Conventional Commits format "
            "'<type>(<optional scope>): <lowercase description>'"
        )
    else:
        if match.group("breaking") and not BREAKING_FOOTER_RE.search(body):
            errors.append(
                "breaking change marked with '!' must include a 'BREAKING CHANGE:' footer"
            )

    if len(subject) >= MAX_SUBJECT_LENGTH:
        errors.append(f"subject is {len(subject)} characters (must be under {MAX_SUBJECT_LENGTH})")

    if subject.endswith("."):
        errors.append("subject must not end with a trailing period")

    if ATTRIBUTION_RE.search(body):
        errors.append("AI attribution lines are not allowed")

    return errors


def git_commits(base: str, head: str) -> list[tuple[str, str]]:
    rev_list = subprocess.run(
        ["git", "rev-list", "--no-merges", f"{base}..{head}"],
        capture_output=True,
        text=True,
        check=True,
    )
    commits: list[tuple[str, str]] = []
    for sha in rev_list.stdout.splitlines():
        if not sha:
            continue
        msg = subprocess.run(
            ["git", "show", "-s", "--format=%B", sha],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        commits.append((sha, msg))
    return commits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", help="Validate a single commit message string.")
    parser.add_argument("base", nargs="?", help="Base git ref or SHA.")
    parser.add_argument("head", nargs="?", help="Head git ref or SHA.")
    args = parser.parse_args(argv)

    if args.message is not None:
        errors = validate_message(args.message)
        if errors:
            for error in errors:
                print(f"error: {error}", file=sys.stderr)
            return 1
        return 0

    if not args.base or not args.head:
        parser.error("provide either --message or both <base> and <head>")

    commits = git_commits(args.base, args.head)
    failures = 0
    for sha, message in commits:
        errors = validate_message(message)
        if errors:
            failures += 1
            subject = message.strip().splitlines()[0] if message.strip() else "<empty>"
            print(f"{sha[:7]} {subject}", file=sys.stderr)
            for error in errors:
                print(f"  - {error}", file=sys.stderr)

    if failures:
        return 1
    print(f"Checked {len(commits)} non-merge commit(s): all valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
