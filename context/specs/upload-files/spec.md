# Uploads: images and text files, and unreadable files refused

Story: #1 (task #6)

Status: draft

## Spec

- Behaviour: a designer uploads PDFs, images and plain-text files in one go. The extraction reads
  each image as a page and each text file as pages of text. A file it can't read is refused before
  the run starts, with its name and the reason: a damaged or password-protected PDF, a damaged
  image, an image above 89 megapixels, a multi-page TIFF above 178 megapixels in all or above 100
  pages, a PostScript or EPS file, an SVG, a text file that is empty (also when it holds only
  spaces and soft hyphens) or isn't UTF-8, a name that is no file name (`.`, `..`, a null
  character) or that is too long for the files the skill makes from it (above 224 bytes of UTF-8
  without `.pdf`), or any other kind of file. The contents decide the type, not the name. Two
  uploads with the same name, or that become the same PDF for the skill (`board.png` and
  `board.png.pdf`), are refused, so neither is lost.
- Out of scope: other text encodings, and text in scripts outside Windows-1252 or with control
  characters (refused with the character named). A non-breaking space becomes a space and a soft
  hyphen is left out, as the PDF font draws both wrong.

Success criteria:

- [x] A damaged or password-protected PDF gets a 400 that names it and says why; nothing starts.
- [x] PNG, JPG, WebP and the other image types the import screen takes are accepted and reach the
  skill as one page each, at the size the skill renders them (300 dpi) with exactly their own
  pixels, upright, with 16-bit grayscale scaled to 8 bits and transparency on white. Each page of a
  multi-page TIFF is a page of its own; an animation gives its first frame. Pillow opens no other
  type, so an EPS never reaches Ghostscript.
- [x] An image or TIFF page above Pillow's own limit of 89 megapixels is refused from its header,
  before it is decoded. So is a multi-page TIFF above twice that limit (178 megapixels) in all, as
  every page is held in memory until the PDF is written; a 20-page A4 scan at 300 dpi (about 174
  megapixels) passes. A TIFF of more than 100 pages is refused too, counted no further than page
  101, as writing the PDF takes time that grows with the square of the page count.
- [x] Whether a text file is an SVG is checked in time linear in its length, on both sides.
- [x] PostScript, EPS and SVG are refused on both sides, by their contents.
- [x] A UTF-8 text file is accepted and reaches the skill as pages with a text layer. A word
  longer than a line (80 characters) stays whole, also at its hyphens, on a line of its own,
  made narrower to fit. A word longer than 1,000 characters is split over lines of 1,000, as
  PDFium's text layer keeps at most 32,767 characters of one line.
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
4. [x] Task: fix the review of #201: load every PDF page, exact image pixels, check types by
   contents, Pillow's ValueError, 16-bit grayscale, odd text characters, clashing names.
   Check: `tests/test_uploads.py`, `tests/test_api.py`.
5. [x] Task: the import screen takes the same types (`acceptedFiles.ts`, `errorWords.ts`).
   Check: `acceptedFiles.test.ts`, `errorWords.test.ts`, `ImportScreen.test.tsx`.
6. [x] Task: fix the review of #234: the file list without the PDFs of image uploads, Pillow only
   for the image types the import screen takes, PostScript and SVG refused, a pixel limit, every
   TIFF page, the upload check outside the event loop.
   Check: `tests/test_uploads.py`, `tests/test_api.py`, `tests/test_activity.py`,
   `acceptedFiles.test.ts`.
7. [x] Task: fix the second review of #234: the SVG check without backtracking, a limit for all
   pages of a TIFF together.
   Check: `tests/test_uploads.py`, `acceptedFiles.test.ts`.
8. [x] Task: fix the third review of #234: a limit of 100 pages for a TIFF.
   Check: `tests/test_uploads.py`.
9. [x] Task: fix the fourth review of #234: names that are no file name or too long, a text of
   only soft hyphens, a text file named `.docx` or `.heic` taken on both sides,
   long words kept whole, a cut image refused instead of read as text, the reason per refused
   file also when a name or reason holds `; `.
   Check: `tests/test_uploads.py`, `tests/test_api.py`, `acceptedFiles.test.ts`,
   `errorWords.test.ts`, `ImportScreen.test.tsx`.
10. [x] Task: fix the review of task 9: a cut PBM, PGM or PPM refused only when it is named so,
    as their plain form is text; room in a name for the longest file name the skill makes; a
    null character in a name refused; a long word kept whole at its hyphens;
    a word above 1,000 characters split, so no text is lost; the same empty text on both sides;
    a refused file found by the name the browser sent (`%22` for a quote).
    Check: `tests/test_uploads.py`, `tests/test_api.py`, `acceptedFiles.test.ts`,
    `errorWords.test.ts`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [ ] Status at the top is `done`.
