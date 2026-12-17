import io
import random
import re
import string
import time

import pypdfium2 as pdfium
import pytest
from pdfs import PASSWORD_PROTECTED, image_header, pdf_bytes, png, tiff
from PIL import EpsImagePlugin, Image

from app.extraction import workspace
from app.extraction.skill import prepare
from app.extraction.workspace import (
    TEXT_LINES_PER_PAGE,
    ExtractionError,
    UnreadableFileError,
    Workspace,
    as_pdf,
    refused_files,
)


def pages(data: bytes) -> list[pdfium.PdfPage]:
    return list(pdfium.PdfDocument(data))


def page_text(page: pdfium.PdfPage) -> str:
    return page.get_textpage().get_text_range()


def test_a_readable_pdf_is_kept_as_it_is():
    data = pdf_bytes(2)

    assert as_pdf("rules.pdf", data) == data


@pytest.mark.parametrize(
    ("name", "data", "reason"),
    [
        ("rules.pdf", PASSWORD_PROTECTED, "the PDF is password-protected"),
        ("rules.pdf", pdf_bytes()[:200], "the PDF is damaged or not a PDF"),
        ("rules.pdf", b"Shuffle the deck.", "the PDF is damaged or not a PDF"),
        ("board.png", png()[:100], "the image is damaged"),
        ("board.ppm", b"P6 1 1 0\n\x00\x00\x00", "the image is damaged"),
        ("board.ppm", b"P3\n2 2\n255\n255 0 0\n", "the image is damaged"),
        ("data.bin", b"\x00\x01\x02", "not a PDF, an image or a UTF-8 text file"),
        ("rules.txt", b"\xff\xfe broken", "not a PDF, an image or a UTF-8 text file"),
        ("rules.txt", b" \n\t\n", "the text file is empty"),
        ("rules.txt", "\u00ad\n\u00ad\u00a0".encode(), "the text file is empty"),
        ("rules.txt", "Zasady gry: łódź".encode(), "a character the PDF font lacks ('ł')"),
        ("rules.txt", b"Roll\x7f twice.", "a character the PDF font lacks ('\\x7f')"),
        ("rules.txt", b"Roll\x1b twice.", "a character the PDF font lacks ('\\x1b')"),
    ],
)
def test_an_unreadable_upload_is_refused_with_the_reason(name, data, reason):
    with pytest.raises(UnreadableFileError, match=re.escape(reason)):
        as_pdf(name, data)


EPS = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n0 0 moveto 10 10 lineto stroke\n"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'


def pcx() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(output, "PCX")
    return output.getvalue()


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("card.eps", EPS),
        ("rules.ps", b"%!PS\n/Courier findfont 10 scalefont setfont\n"),
        ("card.eps", b"\xc5\xd0\xd3\xc6" + bytes(26) + EPS),
    ],
)
def test_postscript_is_refused_and_never_reaches_ghostscript(monkeypatch, name, data):
    def ghostscript(*_: object, **__: object) -> None:
        raise AssertionError("Ghostscript ran on an upload")

    monkeypatch.setattr(EpsImagePlugin, "has_ghostscript", lambda: True)
    monkeypatch.setattr(EpsImagePlugin, "Ghostscript", ghostscript)

    with pytest.raises(UnreadableFileError, match="a PostScript or EPS file; save it as PDF"):
        as_pdf(name, data)


def test_an_image_type_the_import_screen_does_not_take_is_refused():
    with pytest.raises(UnreadableFileError, match="not a PDF, an image or a UTF-8 text file"):
        as_pdf("board.pcx", pcx())


@pytest.mark.parametrize(
    "data",
    [
        SVG,
        b'<?xml version="1.0"?>\n<!-- drawn by hand -->\n<!DOCTYPE svg>\n' + SVG,
        b"\xef\xbb\xbf  <SVG>\n</SVG>",
    ],
)
def test_an_svg_is_refused_whatever_its_name(data):
    for name in ("card.svg", "card.txt"):
        with pytest.raises(UnreadableFileError, match="an SVG image; save it as PNG or PDF"):
            as_pdf(name, data)


@pytest.mark.parametrize("count", [40, 5000])
def test_a_text_of_many_comments_is_checked_for_svg_in_linear_time(count):
    # A regular expression with a comment in a repeated group took over 30 s on 28 comments, and
    # twice as long for each comment more.
    comments = b" " + b"<!---->" * count
    started = time.perf_counter()

    assert as_pdf("rules.txt", comments).startswith(b"%PDF-")
    with pytest.raises(UnreadableFileError, match="an SVG image"):
        as_pdf("card.txt", comments + SVG)
    assert time.perf_counter() - started < 1


def test_a_text_that_mentions_svg_is_read_as_text():
    (page,) = pages(as_pdf("rules.txt", b"Draw each card as an <svg> file."))

    assert page_text(page).strip() == "Draw each card as an <svg> file."


def test_an_image_above_the_pixel_limit_is_refused_before_it_is_decoded():
    # Pillow only warns here; the upload check refuses.
    with (
        pytest.warns(Image.DecompressionBombWarning),
        pytest.raises(
            UnreadableFileError, match="the image is too large; save it at 89 megapixels or less"
        ),
    ):
        as_pdf("board.png", image_header(10_000, 9_000))


def test_the_pixel_limit_is_the_one_pillow_warns_at():
    assert workspace.MAX_IMAGE_PIXELS == Image.MAX_IMAGE_PIXELS


def test_each_frame_of_a_tiff_becomes_a_page_of_its_own_size_and_turn():
    data = tiff((60, 30, 1), (40, 80, 1), (50, 20, 6))

    sizes = [rendered(page).size for page in pages(as_pdf("scan.tif", data))]

    assert sizes == [(60, 30), (40, 80), (20, 50)]


def test_a_tiff_with_a_frame_above_the_pixel_limit_is_refused(monkeypatch):
    monkeypatch.setattr(workspace, "MAX_IMAGE_PIXELS", 2_000)

    with pytest.raises(UnreadableFileError, match="the image is too large"):
        as_pdf("scan.tif", tiff((40, 40, 1), (60, 40, 1)))


def test_a_tiff_whose_pages_are_too_large_together_is_refused_before_one_is_decoded(monkeypatch):
    monkeypatch.setattr(workspace, "MAX_TIFF_PIXELS", 3_000)
    monkeypatch.setattr(workspace, "_on_white", _never_decoded)

    with pytest.raises(UnreadableFileError, match="the pages of the image are too large together"):
        as_pdf("scan.tif", tiff((40, 40, 1), (40, 40, 1)))


def _never_decoded(image):
    raise AssertionError("a page was decoded before the size check")


class _Scan:
    """The header sizes of a multi-page scan, without any pixels. It counts the pages it is asked
    for, as a TIFF reads a page header for each."""

    def __init__(self, pages: int, width: int, height: int):
        self.pages = pages
        self.width = width
        self.height = height
        self.format = "TIFF"
        self.highest_seek = 0

    def seek(self, index: int) -> None:
        assert index >= 0
        self.highest_seek = max(self.highest_seek, index)
        if index >= self.pages:
            raise EOFError("no more images in TIFF file")


A4_AT_300_DPI = (2480, 3508)


def test_a_twenty_page_a4_scan_passes_the_size_check():
    workspace._check_pixels(_Scan(20, *A4_AT_300_DPI), 20)


def test_a_twenty_one_page_a4_scan_is_refused_by_the_size_check():
    with pytest.raises(UnreadableFileError, match="split it into files of 178 megapixels or less"):
        workspace._check_pixels(_Scan(21, *A4_AT_300_DPI), 21)


def test_a_tiff_of_a_hundred_pages_is_accepted():
    assert len(pages(as_pdf("scan.tif", tiff(*[(1, 1, 1)] * 100)))) == 100


def test_a_tiff_of_a_hundred_and_one_pages_is_refused_before_one_is_decoded(monkeypatch):
    monkeypatch.setattr(workspace, "_on_white", _never_decoded)

    with pytest.raises(UnreadableFileError, match="split it into files of 100 pages or less"):
        as_pdf("scan.tif", tiff(*[(1, 1, 1)] * 101))


def test_the_pages_of_a_tiff_are_counted_only_up_to_one_above_the_limit():
    scan = _Scan(5000, 1, 1)

    with pytest.raises(UnreadableFileError, match="more than 100 pages"):
        list(workspace._frames(scan))
    assert scan.highest_seek == 100


def test_the_limit_for_all_tiff_pages_is_twice_the_one_per_page():
    assert workspace.MAX_TIFF_PIXELS == 178_956_970


def test_an_animated_gif_stays_one_page():
    frames = [Image.new("RGB", (30, 20), colour) for colour in ("red", "blue")]
    upload = io.BytesIO()
    frames[0].save(upload, "GIF", save_all=True, append_images=frames[1:])

    assert len(pages(as_pdf("board.gif", upload.getvalue()))) == 1


def test_two_uploads_with_the_same_name_are_refused():
    uploads = [("rules.pdf", pdf_bytes(1)), ("rules.pdf", pdf_bytes(2))]

    assert refused_files(uploads) == {"rules.pdf": "another upload has the same name"}


def test_two_uploads_that_become_the_same_pdf_are_refused():
    uploads = [("board.png", png()), ("board.png.pdf", pdf_bytes())]

    assert refused_files(uploads) == {
        "board.png.pdf": "as a PDF it has the same name as board.png",
    }


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("", "it has no file name; give it one"),
        (".", "it has no file name; give it one"),
        ("..", "it has no file name; give it one"),
        ("a\0b.txt", "its name has a null character; rename it"),
        ("x" * 251 + ".txt", "its name is too long; give it a shorter name"),
        ("x" * 221 + ".txt", "its name is too long; give it a shorter name"),
        ("é" * 112 + ".txt", "its name is too long; give it a shorter name"),
    ],
)
def test_an_upload_whose_name_is_no_file_name_is_refused(name, reason):
    assert refused_files([(name, b"Roll the dice.")]) == {name: reason}


def test_the_longest_name_that_fits_leaves_room_for_every_file_of_the_skill(ws: Workspace):
    name = "x" * (workspace.MAX_STEM_BYTES - 4) + ".txt"
    (ws.input / name).write_bytes(b"Roll the dice.")

    assert refused_files([(name, b"Roll the dice.")]) == {}
    folder = prepare(ws)
    assert (folder / f"{name}.pdf").exists()
    (folder / f"{name}{workspace.SKILL_LONGEST_SUFFIX}").write_text("{}")


def test_the_skill_folder_refuses_two_uploads_that_become_the_same_pdf(ws: Workspace):
    (ws.input / "board.png").write_bytes(png())
    (ws.input / "board.png.pdf").write_bytes(pdf_bytes())

    with pytest.raises(ExtractionError, match="board.png.pdf"):
        prepare(ws)


def damaged_page(data: bytes) -> bytes:
    """`data` with 40 bytes in its first page object set to 0xFF: PDFium still opens the document
    but cannot load the page."""
    return data[:90] + b"\xff" * 40 + data[130:]


def test_a_pdf_with_a_page_that_does_not_load_is_refused():
    with pytest.raises(UnreadableFileError, match="the PDF is damaged or not a PDF"):
        as_pdf("rules.pdf", damaged_page(pdf_bytes()))


def test_refused_files_names_only_the_unreadable_uploads():
    uploads = [("rules.pdf", pdf_bytes()), ("locked.pdf", PASSWORD_PROTECTED)]

    assert refused_files(uploads) == {"locked.pdf": "the PDF is password-protected"}


def rendered(page: pdfium.PdfPage) -> Image.Image:
    """The page as the skill's `extract.py render` makes it, at 300 dpi."""
    return page.render(scale=300 / 72).to_pil().convert("RGB")


def test_an_image_becomes_one_page_at_300_dpi_on_white():
    (page,) = pages(as_pdf("board.png", png(600, 300)))

    image = rendered(page)
    assert image.size == (600, 300)
    assert image.getpixel((10, 150)) == (255, 255, 255)
    assert image.getpixel((590, 150)) == (255, 0, 0)


def test_a_photo_is_turned_the_way_its_exif_data_says():
    (page,) = pages(as_pdf("card.png", png(600, 300, orientation=6)))

    assert rendered(page).size == (300, 600)


@pytest.mark.parametrize("size", [(1920, 1080), (10, 10), (1269, 952), (333, 77), (1, 1)])
def test_an_image_renders_at_300_dpi_with_its_own_pixels(size):
    noise = Image.frombytes("RGB", size, random.Random(1).randbytes(size[0] * size[1] * 3))
    upload = io.BytesIO()
    noise.save(upload, "PNG")

    (page,) = pages(as_pdf("board.png", upload.getvalue()))

    assert rendered(page).tobytes() == noise.tobytes()


def test_a_16_bit_grayscale_image_keeps_its_shades():
    shades = Image.new("I;16", (2, 1))
    shades.putpixel((0, 0), 0x1000)
    shades.putpixel((1, 0), 0x8000)
    upload = io.BytesIO()
    shades.save(upload, "PNG")

    (page,) = pages(as_pdf("board.png", upload.getvalue()))

    image = rendered(page)
    assert image.getpixel((0, 0)) == (16, 16, 16)
    assert image.getpixel((1, 0)) == (128, 128, 128)


def test_an_image_named_pdf_is_read_as_an_image():
    (page,) = pages(as_pdf("board.pdf", png(600, 300)))

    assert rendered(page).size == (600, 300)


@pytest.mark.parametrize("name", ["rules.docx", "board.heic"])
def test_a_text_file_with_the_name_of_another_type_is_read_as_text(name):
    """`whyRefused` in `acceptedFiles.ts` takes it too: the contents decide."""
    (page,) = pages(as_pdf(name, b"Shuffle the deck."))

    assert page_text(page).strip() == "Shuffle the deck."


@pytest.mark.parametrize(
    "text",
    [
        "BMW cards are red.",
        "P1 starts the game.",
        "P1 10 20 30\nP2 15 25 35",
        "P1 2 1 Roll the dice.",
        "P3\n2 2\n255\n255 0 0\n",
    ],
)
def test_a_text_that_starts_like_an_image_is_read_as_text(text):
    (page,) = pages(as_pdf("rules.txt", text.encode()))

    assert page_text(page).splitlines() == text.splitlines()


def test_a_text_file_becomes_pages_with_its_text():
    text = "Spelregels: één kaart per beurt — €5\n\n" + "word " * 30 + "\nlast line"

    (page,) = pages(as_pdf("rules.txt", text.encode()))

    lines = page_text(page).splitlines()
    assert lines[0] == "Spelregels: één kaart per beurt — €5"
    assert lines[-1] == "last line"
    assert all(len(line) <= 80 for line in lines)


@pytest.mark.parametrize(
    "word", ["https://example.com/" + "a" * 100, "https://example.com/" + "-".join(["part"] * 30)]
)
def test_a_word_longer_than_a_line_stays_whole_inside_the_margins(word):
    text = f"See {word} for the cards."

    (page,) = pages(as_pdf("rules.txt", text.encode()))

    assert page_text(page).split() == text.split()
    textpage = page.get_textpage()
    right_edges = [textpage.get_charbox(i)[2] for i in range(textpage.count_chars())]
    assert max(right_edges) <= workspace.A4[0] - workspace.MARGIN


def test_a_word_longer_than_the_text_layer_holds_is_split_without_losing_text():
    word = "".join(random.Random(2).choice(string.ascii_letters) for _ in range(40_000))

    text = "".join(page_text(page) for page in pages(as_pdf("rules.txt", word.encode())))

    assert "".join(text.split()) == word
    assert max(len(part) for part in text.split()) == workspace.TEXT_LONGEST_WORD


def test_a_non_breaking_space_and_a_soft_hyphen_become_what_they_show():
    text = "Pay 2\u00a0coins for a draw\u00adback."

    (page,) = pages(as_pdf("rules.txt", text.encode()))

    assert page_text(page).strip() == "Pay 2 coins for a drawback."


def test_a_long_text_file_goes_on_to_the_next_page():
    text = "\n".join(f"line {number}" for number in range(TEXT_LINES_PER_PAGE + 1))

    first, second = pages(as_pdf("rules.txt", text.encode()))

    assert page_text(second).strip() == f"line {TEXT_LINES_PER_PAGE}"
    assert f"line {TEXT_LINES_PER_PAGE - 1}" in page_text(first)


def test_the_skill_folder_gets_every_upload_as_a_pdf(ws: Workspace):
    rules = pdf_bytes()
    (ws.input / "rules.pdf").write_bytes(rules)
    (ws.input / "board.png").write_bytes(png())
    (ws.input / "notes.txt").write_bytes(b"Shuffle the deck.")

    workdir = prepare(ws)

    assert sorted(path.name for path in workdir.iterdir() if path.is_file()) == [
        "board.png.pdf",
        "notes.txt.pdf",
        "rules.pdf",
    ]
    assert (workdir / "rules.pdf").read_bytes() == rules
    assert "Shuffle the deck." in page_text(pages((workdir / "notes.txt.pdf").read_bytes())[0])
