# Uploads: images and text files, and unreadable files refused

Story: #1 (task #6)

Status: draft

## Spec

- Behaviour: a designer uploads PDFs, images and plain-text files in one go. The extraction reads
  each image as a page and each text file as pages of text. A file it can't read is refused before
  the run starts, with its name and the reason: a damaged or password-protected PDF, a damaged
  image, a text file that is empty or isn't UTF-8, or any other kind of file.
- Out of scope: the upload page (#139), other text encodings, and text in scripts outside
  Windows-1252 (refused with the character named).

Success criteria:

- [x] A damaged or password-protected PDF gets a 400 that names it and says why; nothing starts.
- [x] PNG, JPG, WebP and other images Pillow reads are accepted and reach the skill as one page each,
  at the size the skill renders them (300 dpi), upright and with transparency on white.
- [x] A UTF-8 text file is accepted and reaches the skill as pages with a text layer.
- [x] The skill copy is unchanged, and the reuse key still ignores file names and order.

## Plan

- `backend/app/extraction/workspace.py`: `as_pdf` turns an upload into a PDF or raises
  `UnreadableFileError`; `refused_files` collects the reasons for the API and the CLI.
- `backend/app/extraction/skill.py`: `prepare` writes each upload into `work/skill/` as a PDF
  (`board.png` as `board.png.pdf`). `input/` keeps the uploads as they are.
- Dependencies: `pypdfium2` and `pillow` move from the dev group to the runtime dependencies. Both
  are in `uv.lock` already; the skill's `extract.py` opens PDFs with the same PDFium.
- Decisions: [0011](../../decisions/0011-module-boundaries.md) (`refused_files` stays in
  `workspace.py`), [0014](../../decisions/0014-reuse-one-extraction-across-runs.md) (the key is
  the hash of the upload contents).

## Tasks

1. [x] Task: refuse PDFs that PDFium can't open, with the reason.
   Check: `tests/test_uploads.py`, `test_password_protected_pdf_is_refused`.
2. [x] Task: turn images and text files into PDFs, and refuse what is neither.
   Check: `tests/test_uploads.py`; the skill's `extract.py render` on a converted WebP and text file.
3. [x] Task: give the skill session every upload as a PDF.
   Check: `test_the_skill_folder_gets_every_upload_as_a_pdf`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [ ] Status at the top is `done`.
