"""What the agent is told to do about each kind of flag of the checks."""

ONLY_THE_IMAGE = (
    "Decide only from the image: never guess, and never set a value to agree with the rules or a "
    "count check. If the image doesn't settle it, leave it."
)

HELP = {
    "conflict": (
        "CONFLICT is a value without a majority. Record what the image shows in `overrides`: "
        '`"d042": {"set": {"fields.gold": 3}, "reason": "counted 3 filled circles at full size"}`. '
        "Keys are `kind`, `title`, `text`, `fields.<name>`; use an item key (`work/items/<key>`) "
        "instead of a design id when only one copy differs. Override `kind` only for a design or "
        "two that readers misjudge, and then also set its fields that stay in CONFLICT. "
        + ONLY_THE_IMAGE
        + " `assemble` with `force` marks what is left `low` confidence."
    ),
    "text": (
        "TEXT UNCERTAIN is text readers disagree on, often illegible decorative print. Set the "
        "text from the image with a `text` override (`back` for text on a component's own back), "
        "or drop the illegible part, with the reason."
    ),
    "spelling": (
        "SPELLING is a misspelled word a reader saw that the voted title or text has corrected. "
        "It is usually a real typo: if the image shows it, override `title` or `text` as printed."
    ),
    "description": (
        "Readers take values from the wrong place when a description doesn't match, often all in "
        "the same way, so voting can't catch it. Rewrite each flagged description where they say, "
        "checking one crop, and call `read`: it reads that kind again."
    ),
    "back": (
        "Identical backs usually mean one kind. If the mix is real, record it in `back_kinds` "
        '(`{"b02": ["kind_a", "kind_b"]}`).'
    ),
    "count": (
        "On a count mismatch, the total is the files' items plus `rules_items`. Re-check the "
        "designs involved at full size and fix only what the image shows. If the files really "
        "differ from the rules, leave it and say so in `extraction_notes`. A mismatch caused by "
        "`rules_items` is fixed there, not by overrides."
    ),
    "no_majority": (
        "NO MAJORITY includes passages only some readers transcribed: readers drop text far more "
        "often than they invent it, so check the image before accepting the shorter version. Fix "
        'rules text with `rules_fixes` (`{"find": "...", "replace": "..."}`, applied to the '
        "assembled text), with `find` long enough to match only the intended place."
    ),
    "rules_spelling": (
        "SPELLING here is a misspelled word proofreaders saw that the transcription has "
        "corrected: usually a real typo, almost always when Tesseract also reads it as printed. "
        "Open the region image and restore it with `rules_fixes` if the image shows it; never "
        "dismiss one without looking."
    ),
}
