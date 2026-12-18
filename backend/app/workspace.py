"""The folder of one run, and the uploads the extraction can read.

`Workspace` owns every path of a run folder:

<run>/run.json               the run's status (`run/run_models.py`)
<run>/events.jsonl           its events, one per line
<run>/analysis_request.json  the designer numbers of a run that has an analysis
<run>/input/                 the uploaded files: PDFs, images and plain-text files
<run>/work/                  what the run makes: the skill session's folder `skill/`, its
                             recording session.jsonl, proposal.json
<run>/results/               rules.md, components.json, game_model_v1.json
<run>/analysis/              the analysis session's folder, its output in `out/`
"""

import ctypes
import io
import json
import re
import textwrap
from collections.abc import Iterator
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image, ImageOps, UnidentifiedImageError


class ExtractionError(Exception):
    """The extraction cannot start or go on."""


def load_json(path: Path, default: object = None) -> object:
    """The JSON in `path`, or `default` when the file does not exist."""
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path: Path, data: object) -> None:
    """Writes `data` as JSON, indented by one space, and makes the folder when needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False))


IMAGE_FORMATS = [
    "AVIF",
    "BMP",
    "GIF",
    "ICO",
    "JPEG",
    "PNG",
    "PPM",
    "PSD",
    "QOI",
    "TGA",
    "TIFF",
    "WEBP",
]
"""The image types the import screen takes (`IMAGE` in `acceptedFiles.ts` of the frontend).
Pillow reads more, such as EPS through Ghostscript; those uploads are refused."""
MAX_IMAGE_PIXELS = 89_478_485
"""Pillow's own limit (`Image.MAX_IMAGE_PIXELS`), where it only warns up to twice as many pixels:
a larger image takes gigabytes to convert."""
MAX_TIFF_PIXELS = 2 * MAX_IMAGE_PIXELS
"""The limit for all pages of a multi-page TIFF together, as every page is held in memory until the
PDF is written. A 20-page A4 scan at 300 dpi (about 174 megapixels) stays under it."""
MAX_TIFF_PAGES = 100
"""The most pages of a multi-page TIFF: writing the PDF takes time that grows with the square of
the page count, so 5000 tiny pages in under 1 MB would take minutes."""
NETPBM_SUFFIXES = (".pbm", ".pgm", ".pnm", ".ppm")
"""The names of PBM, PGM and PPM images (`IMAGE` in `acceptedFiles.ts`). Their plain form is text,
so the name says whether a cut one is an image or a text such as "P1 10 20 30"."""
POSTSCRIPT_STARTS = (b"%!PS", b"\xc5\xd0\xd3\xc6")
"""PostScript and EPS, as text or with the binary header of a DOS EPS."""
IMAGE_DPI = 300
"""The skill renders pages at 300 dpi, so an image becomes a page it renders at its own size."""
IMAGE_PAGE_SHRINK_PX = 0.01
"""The image page is this many pixels smaller than the image: see `_pixels_pdf`."""
IMAGE_MATRIX_SHRINK_PT = 0.0024
"""The image on the page is this many points smaller than the page: see `_pixels_pdf`."""
TEXT_FONT = b"Courier"
TEXT_FONT_SIZE = 10
TEXT_LINE_HEIGHT = 12
TEXT_LINE_LENGTH = 80
"""Characters per line: Courier is 0.6 of its size wide, so 80 fit inside the margins of A4."""
TEXT_LONGEST_WORD = 1_000
"""A word longer than this is split over lines: PDFium's text layer keeps at most 32,767 characters
of one text object, and a line of more is narrowed too far to read."""
TEXT_LINES_PER_PAGE = 61
TEXT_REPLACEMENTS = str.maketrans({"\u00a0": " ", "\u00ad": None})
"""Characters in Windows-1252 that the standard font draws as `ÿ`: a non-breaking space becomes a
space, and a soft hyphen goes, as neither shows in running text."""
CONTROL_CHARACTERS = re.compile("[\x01-\x08\x0e-\x1b\x1f\x7f]")
"""Control characters in Windows-1252 that the standard font draws as `ÿ`. Tabs and line breaks
are not here: the text is split into lines on them first."""
A4 = (595, 842)
MARGIN = 50
MAX_NAME_BYTES = 255
"""The longest file name Linux and macOS store, in bytes of UTF-8, not in characters."""
SKILL_LONGEST_SUFFIX = "_p9999_r999_c999.proof1_99.json"
"""The longest name the skill makes from the stem of a PDF in its folder (`board.png` for
`board.png.pdf`): the proofreading of one item, `{item_key}.proof{h}_{n}.json` in `extract.py`,
with room for a page number of 4 digits, a row and a column of 3 and 99 reads."""
MAX_STEM_BYTES = MAX_NAME_BYTES - len(SKILL_LONGEST_SUFFIX)


class UnreadableFileError(ExtractionError):
    """An upload the extraction cannot read; the message says why."""


class _NotTextError(UnreadableFileError):
    """The upload is no UTF-8 text at all, as opposed to a text the extraction cannot use."""


class _DamagedImageError(UnreadableFileError):
    """The upload has a whole image header but its pixels fail."""


def as_pdf(name: str, data: bytes) -> bytes:
    """The upload as a PDF the skill can read: a PDF as it is, an image as a page of its own, a
    plain-text file as pages of text. Raises `UnreadableFileError` with the reason.

    The contents decide, not the name: a PNG named `board.pdf` is an image. A text can start
    like an image ("BMW" as a BMP, "P1" as a PBM), so a failed image is tried as text too."""
    if data.startswith(b"%PDF-"):
        _check_pdf(data)
        return data
    if data.startswith(POSTSCRIPT_STARTS):
        raise UnreadableFileError("a PostScript or EPS file; save it as PDF")
    image_error: UnreadableFileError | None = None
    try:
        return _image_pdf(data)
    except UnidentifiedImageError:
        pass
    except _DamagedImageError as error:
        if Path(name).suffix.lower() in NETPBM_SUFFIXES:
            raise
        image_error = error
    except UnreadableFileError as error:
        image_error = error
    if Path(name).suffix.lower() == ".pdf":
        # PDFium also reads a PDF with bytes before its header; anything else gets the PDF reason.
        _check_pdf(data)
        return data
    try:
        text = _plain_text(data)
    except _NotTextError:
        if image_error:
            raise image_error from None
        raise
    return _text_pdf(text)


def skill_file_name(name: str) -> str:
    """The name of an upload as a PDF in the skill's folder: `board.png` as `board.png.pdf`."""
    return name if Path(name).suffix.lower() == ".pdf" else f"{name}.pdf"


def refused_files(uploads: list[tuple[str, bytes]]) -> dict[str, str]:
    """The uploads the extraction cannot read or cannot tell apart, each with the reason."""
    refused = _clashing_names([name for name, _ in uploads])
    for name, data in uploads:
        if name in refused:
            continue
        if name_problem := _name_problem(name):
            refused[name] = name_problem
            continue
        try:
            as_pdf(name, data)
        except UnreadableFileError as error:
            refused[name] = str(error)
    return refused


def _name_problem(name: str) -> str | None:
    """Why `name` cannot be a file in `input/` and in the skill's folder, or None when it can."""
    if name in ("", ".", ".."):
        return "it has no file name; give it one"
    if "\0" in name:
        return "its name has a null character; rename it"
    if len(Path(skill_file_name(name)).stem.encode()) > MAX_STEM_BYTES:
        return "its name is too long; give it a shorter name"
    return None


def _clashing_names(names: list[str]) -> dict[str, str]:
    """Names that would make one upload overwrite another, in `input/` or in the skill's folder."""
    clashing = {}
    first_with_skill_name: dict[str, str] = {}
    for name in names:
        if names.count(name) > 1:
            clashing[name] = "another upload has the same name"
            continue
        first = first_with_skill_name.setdefault(skill_file_name(name), name)
        if first != name:
            clashing[name] = f"as a PDF it has the same name as {first}"
    return clashing


def refusal_message(refused: dict[str, str]) -> str:
    reasons = "; ".join(f"{name}: {reason}" for name, reason in refused.items())
    return f"Only readable PDFs, images and plain-text files are accepted. Refused: {reasons}"


def _check_pdf(data: bytes) -> None:
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        if error.err_code == pdfium_c.FPDF_ERR_PASSWORD:
            raise UnreadableFileError("the PDF is password-protected") from error
        raise UnreadableFileError("the PDF is damaged or not a PDF") from error
    try:
        _load_every_page(document)
    finally:
        document.close()


def _load_every_page(document: pdfium.PdfDocument) -> None:
    """PDFium opens a document whose pages are damaged; the skill would fail on the first render."""
    for index in range(len(document)):
        try:
            page = document[index]
        except pdfium.PdfiumError as error:
            raise UnreadableFileError("the PDF is damaged or not a PDF") from error
        page.close()


def _image_pdf(data: bytes) -> bytes:
    try:
        image = Image.open(io.BytesIO(data), formats=IMAGE_FORMATS)
    except Image.DecompressionBombError as error:
        raise _too_large() from error
    except UnidentifiedImageError:
        # Also an OSError, but it means the upload is no image: `as_pdf` tries it as text.
        raise
    except (OSError, ValueError) as error:
        # Pillow raises ValueError too for some damaged headers, such as a PPM with maxval 0.
        raise UnreadableFileError("the image is damaged") from error
    with image:
        try:
            pages = [_on_white(frame) for frame in _frames(image)]
        except Image.DecompressionBombError as error:
            # A GIF checks the size of a frame again when it loads it.
            raise _too_large() from error
        except (OSError, ValueError) as error:
            raise _DamagedImageError("the image is damaged") from error
    return _pixels_pdf(pages)


def _frames(image: Image.Image) -> Iterator[Image.Image]:
    """Each page of a multi-page TIFF, such as a scan, or else the first frame: the frames of an
    animation are not pages. The sizes of all pages are checked before the first is decoded."""
    count = _page_count(image) if image.format == "TIFF" else 1
    _check_pixels(image, count)
    for index in range(count):
        image.seek(index)
        yield image


def _page_count(image: Image.Image) -> int:
    """The pages of a TIFF, counted up to one above `MAX_TIFF_PAGES`: `n_frames` reads every page
    header of a file of thousands."""
    count = 1
    while count <= MAX_TIFF_PAGES:
        try:
            image.seek(count)
        except EOFError:
            break
        count += 1
    return count


def _check_pixels(image: Image.Image, count: int) -> None:
    """Refuses more pages than `MAX_TIFF_PAGES`, a page above the limit per image, or pages above
    the limit together, from the headers only."""
    if count > MAX_TIFF_PAGES:
        raise UnreadableFileError(
            f"the image has more than {MAX_TIFF_PAGES} pages; split it into files of"
            f" {MAX_TIFF_PAGES} pages or less"
        )
    total = 0
    for index in range(count):
        image.seek(index)
        pixels = image.width * image.height
        if pixels > MAX_IMAGE_PIXELS:
            raise _too_large()
        total += pixels
    if total > MAX_TIFF_PIXELS:
        limit = MAX_TIFF_PIXELS // 1_000_000
        raise UnreadableFileError(
            f"the pages of the image are too large together; split it into files of {limit}"
            " megapixels or less"
        )


def _too_large() -> UnreadableFileError:
    limit = MAX_IMAGE_PIXELS // 1_000_000
    return UnreadableFileError(f"the image is too large; save it at {limit} megapixels or less")


def _on_white(image: Image.Image) -> Image.Image:
    """`image` upright, in 8-bit RGB, with transparent parts on white: they would come out black."""
    # Phone photos are stored sideways with the turn in their EXIF data.
    pixels = _eight_bit(ImageOps.exif_transpose(image)).convert("RGBA")
    on_white = Image.new("RGB", pixels.size, "white")
    on_white.paste(pixels, mask=pixels.getchannel("A"))
    return on_white


def _eight_bit(image: Image.Image) -> Image.Image:
    """`image` with 16-bit grayscale scaled to 8 bits: converted as it is, every shade above 255
    would come out white."""
    if not image.mode.startswith("I;16"):
        return image
    return image.convert("I").point(lambda value: value / 256).convert("L")


def _pixels_pdf(images: list[Image.Image]) -> bytes:
    """A page per image that the skill renders at 300 dpi as exactly the pixels of the image."""
    document = pdfium.PdfDocument.new()
    try:
        for image in images:
            _pixels_page(document, image)
        output = io.BytesIO()
        document.save(output)
    finally:
        document.close()
    return output.getvalue()


def _pixels_page(document: pdfium.PdfDocument, image: Image.Image) -> None:
    # A page of exactly the image's size renders one pixel too large, because the stored size
    # rounds up, and the image is then resampled. A page a little smaller, with the image a little
    # smaller still, renders at exactly the image's own pixels.
    page_width, page_height = (
        (size - IMAGE_PAGE_SHRINK_PX) * 72 / IMAGE_DPI for size in image.size
    )
    image_width = page_width - IMAGE_MATRIX_SHRINK_PT
    image_height = page_height - IMAGE_MATRIX_SHRINK_PT
    page = document.new_page(page_width, page_height)
    # PDFium stores the pixels without loss; Pillow's own PDF writer makes them a JPEG.
    image_object = pdfium.PdfImage.new(document)
    image_object.set_bitmap(pdfium.PdfBitmap.from_pil(image))
    image_object.set_matrix(pdfium.PdfMatrix().scale(image_width, image_height))
    page.insert_obj(image_object)
    page.gen_content()


def _plain_text(data: bytes) -> str:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise _NotTextError("not a PDF, an image or a UTF-8 text file") from error
    if "\0" in text:
        raise _NotTextError("not a PDF, an image or a UTF-8 text file")
    if not text.translate(TEXT_REPLACEMENTS).strip():
        # A text of only soft hyphens would become a PDF without pages.
        raise UnreadableFileError("the text file is empty")
    if _is_svg(text):
        raise UnreadableFileError("an SVG image; save it as PNG or PDF")
    text = text.translate(TEXT_REPLACEMENTS)
    try:
        text.encode("cp1252")
    except UnicodeEncodeError as error:
        # The PDF's standard font has only these characters; the others would come out wrong.
        raise _lacking_character(text[error.start]) from error
    if control := CONTROL_CHARACTERS.search(text):
        raise _lacking_character(control.group())
    return text


def _is_svg(text: str) -> bool:
    """Whether `text` is an SVG: an `<svg` tag after only whitespace, an XML declaration, comments
    and a doctype. An SVG is XML text: read as text, the extraction would read its markup instead
    of the picture. `isSvg` in `acceptedFiles.ts` is the same.

    A scan, not a regular expression: one with a comment in a repeated group backtracks
    exponentially on a text of many comments, and an upload could hang the check."""
    position = _skip_space(text, 0)
    if text[position : position + 5].lower() == "<?xml":
        position = _skip_space(text, _after(text, ">", position))
    while position < len(text):
        if text.startswith("<!--", position):
            position = _skip_space(text, _after(text, "-->", position + 4))
        elif text[position : position + 9].lower() == "<!doctype":
            position = _skip_space(text, _after(text, ">", position))
        else:
            break
    if text[position : position + 4].lower() != "<svg":
        return False
    following = text[position + 4 : position + 5]
    return following in ("/", ">") or following.isspace()


def _skip_space(text: str, position: int) -> int:
    while position < len(text) and text[position].isspace():
        position += 1
    return position


def _after(text: str, end: str, position: int) -> int:
    """The position after the next `end`, or the end of `text` when there is none."""
    found = text.find(end, position)
    return len(text) if found == -1 else found + len(end)


def _lacking_character(character: str) -> UnreadableFileError:
    return UnreadableFileError(
        f"the text has a character the PDF font lacks ({character!r}); upload it as a PDF"
    )


def _text_pdf(text: str) -> bytes:
    lines = [
        wrapped
        for line in text.expandtabs(4).splitlines()
        # A word longer than a line stays whole, also at its hyphens: split, its parts would be
        # read as two words.
        for wrapped in (_wrap(line) or [""])
    ]
    document = pdfium.PdfDocument.new()
    font = pdfium_c.FPDFText_LoadStandardFont(document.raw, TEXT_FONT)
    try:
        for start in range(0, len(lines), TEXT_LINES_PER_PAGE):
            _text_page(document, font, lines[start : start + TEXT_LINES_PER_PAGE])
        output = io.BytesIO()
        document.save(output)
    finally:
        pdfium_c.FPDFFont_Close(font)
        document.close()
    return output.getvalue()


def _wrap(line: str) -> list[str]:
    wrapped = textwrap.wrap(line, TEXT_LINE_LENGTH, break_long_words=False, break_on_hyphens=False)
    return [
        part[start : start + TEXT_LONGEST_WORD]
        for part in wrapped
        for start in range(0, len(part), TEXT_LONGEST_WORD)
    ]


def _text_page(document: pdfium.PdfDocument, font: pdfium_c.FPDF_FONT, lines: list[str]) -> None:
    width, height = A4
    page = document.new_page(width, height)
    for number, line in enumerate(lines, start=1):
        text_object = pdfium_c.FPDFPageObj_CreateTextObj(document.raw, font, TEXT_FONT_SIZE)
        utf16 = ctypes.create_string_buffer(line.encode("utf-16-le") + b"\0\0")
        pdfium_c.FPDFText_SetText(text_object, ctypes.cast(utf16, pdfium_c.FPDF_WIDESTRING))
        top = height - MARGIN - TEXT_LINE_HEIGHT * number
        # A line with a word longer than a line is made narrower, so it stays inside the margins.
        narrowing = min(1, TEXT_LINE_LENGTH / max(len(line), 1))
        pdfium_c.FPDFPageObj_Transform(text_object, narrowing, 0, 0, 1, MARGIN, top)
        pdfium_c.FPDFPage_InsertObject(page.raw, text_object)
    pdfium_c.FPDFPage_GenerateContent(page.raw)
    page.close()


class Workspace:
    """A run folder. The upper-case names are paths relative to the folder, as the run's status
    and the files endpoint give them."""

    INPUT = "input"
    WORK = "work"
    RESULTS = "results"
    STATUS = "run.json"
    EVENTS = "events.jsonl"
    REQUEST = "analysis_request.json"
    SKILL = f"{WORK}/skill"
    SKILL_WORK = f"{SKILL}/work"
    """What the skill's `extract.py` writes, its reader calls among them."""
    SESSION_LOG = f"{WORK}/session.jsonl"
    PROPOSAL = f"{WORK}/proposal.json"
    SUPERVISOR = f"{WORK}/supervisor.json"
    ANALYSIS_COST = f"{WORK}/analysis_cost.json"
    EARLIER = f"{WORK}/earlier"
    """The first try of a Step the Supervisor retried, set aside (`run/retries.py`)."""
    RULES = f"{RESULTS}/rules.md"
    COMPONENTS = f"{RESULTS}/components.json"
    GAME_MODEL = f"{RESULTS}/game_model_v1.json"
    ANALYSIS = "analysis"
    ANALYSIS_OUT = f"{ANALYSIS}/out"
    READER_CALLS = ("reads/*/*.json", "orient/*/*.json", "rules/reads/*.json", "calls/*/*.json")
    """Every reader call file of the skill session in `SKILL_WORK`, as `extract.py cost` counts
    them."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.input = self.root / self.INPUT
        self.work = self.root / self.WORK
        self.results = self.root / self.RESULTS
        self.status_file = self.root / self.STATUS
        self.events_file = self.root / self.EVENTS
        self.request_file = self.root / self.REQUEST
        self.skill = self.root / self.SKILL
        """The folder of the skill session (`extraction/skill.py`)."""
        self.session_log = self.root / self.SESSION_LOG
        """The recording of the skill session (`extraction/session_log.py`), outside its own
        folder."""
        self.proposal = self.root / self.PROPOSAL
        """What the game model proposal cost, and its model."""
        self.supervisor = self.root / self.SUPERVISOR
        """The largest running total the Supervisor session reported (ADR 0015)."""
        self.analysis_cost = self.root / self.ANALYSIS_COST
        """The largest running total the analysis session reported (ADR 0015)."""
        self.earlier = self.root / self.EARLIER
        self.rules = self.root / self.RULES
        self.components = self.root / self.COMPONENTS
        self.game_model = self.root / self.GAME_MODEL
        self.analysis = self.root / self.ANALYSIS
        self.analysis_out = self.root / self.ANALYSIS_OUT

    def create(self) -> "Workspace":
        for folder in (self.input, self.work, self.results):
            folder.mkdir(parents=True, exist_ok=True)
        return self

    def reader_calls(self) -> list[Path]:
        """The reader call files of the skill sessions so far: the one set aside for a retry,
        and the current one."""
        work = self.root / self.SKILL_WORK
        return [
            path
            for folder in (self.earlier_try(work), work)
            for pattern in self.READER_CALLS
            for path in folder.glob(pattern)
        ]

    def earlier_try(self, path: Path) -> Path:
        """Where `path`, a file or folder in `work/`, goes when a retry sets it aside."""
        return self.earlier / path.relative_to(self.work)

    def uploaded_files(self) -> list[str]:
        return [path.name for path in self.uploads()]

    def uploads(self) -> list[Path]:
        return sorted(path for path in self.input.iterdir() if path.is_file())

    def rel(self, path: Path) -> str:
        """A path relative to the run folder."""
        return str(path.resolve().relative_to(self.root))

    def resolve(self, relative: str) -> Path:
        """A path relative to the run folder, refused when it points outside it."""
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ExtractionError(f"{relative!r} is outside the run folder")
        return path
