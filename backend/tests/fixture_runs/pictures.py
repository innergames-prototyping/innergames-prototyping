"""Small made-up pictures for the extraction of a fixture run: pieces, pages and rules blocks.

They stand for what the skill cuts out of the PDFs. Drawn with Pillow, so no image is in git.
"""

from io import BytesIO

from PIL import Image, ImageDraw

INK = (30, 30, 30)
PAPER = (250, 247, 240)
GREY = (150, 150, 150)
COLOURS = {
    "map_tile": (214, 184, 140),
    "token": (230, 150, 150),
    "marker": (214, 184, 140),
    "room_card": (85, 95, 110),
    "round_card": (110, 85, 130),
}


def _png(image: Image.Image) -> bytes:
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def piece(kind: str, title: str) -> bytes:
    """A card with its title on a coloured band, a tile, a token or a marker."""
    colour = COLOURS.get(kind, GREY)
    if kind == "map_tile":
        return _tile(colour, title)
    if kind in ("token", "marker"):
        return _round(colour, title, is_circle=kind == "token")
    image = Image.new("RGB", (120, 168), PAPER)
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 4, 115, 163), outline=INK, width=2)
    draw.rectangle((10, 10, 109, 34), fill=colour)
    draw.text((14, 16), title[:16], fill=PAPER)
    draw.ellipse((44, 74, 76, 106), outline=colour, width=3)
    return _png(image)


def _tile(colour: tuple[int, int, int], shape: str) -> bytes:
    image = Image.new("RGB", (120, 120), colour)
    draw = ImageDraw.Draw(image)
    openings = {
        "Cross": "NESW",
        "Corner": "ES",
        "Straight": "NS",
    }.get(shape, "N")
    ends = {"N": (60, 0), "E": (120, 60), "S": (60, 120), "W": (0, 60)}
    for side in openings:
        draw.line((60, 60, *ends[side]), fill=INK, width=14)
    return _png(image)


def _round(colour: tuple[int, int, int], title: str, *, is_circle: bool) -> bytes:
    image = Image.new("RGB", (100, 100), PAPER)
    draw = ImageDraw.Draw(image)
    if is_circle:
        draw.ellipse((6, 6, 94, 94), fill=colour, outline=INK, width=3)
    else:
        draw.rectangle((6, 26, 94, 74), fill=colour, outline=INK, width=3)
    draw.text((22, 44), title[:10], fill=INK)
    return _png(image)


def page(pieces: int, *, with_outlines: bool = False) -> bytes:
    """A page with `pieces` boxes in rows of three, or with their outlines drawn on."""
    image = Image.new("RGB", (300, 420), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    for index in range(pieces):
        left, top = 20 + (index % 3) * 92, 20 + (index // 3) * 100
        box = (left, top, left + 80, top + 88)
        draw.rectangle(box, fill=(225, 215, 195))
        if with_outlines:
            draw.rectangle(box, outline=(201, 66, 24), width=3)
    return _png(image)


def rules_block(lines: int) -> bytes:
    """A block of rules text: grey lines of different lengths."""
    image = Image.new("RGB", (240, 300), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 20, 140, 32), fill=INK)
    for line in range(lines):
        width = 200 - (line * 37) % 70
        draw.rectangle((20, 50 + line * 18, 20 + width, 58 + line * 18), fill=GREY)
    return _png(image)


def survey(pages: int) -> bytes:
    """The pages of one document side by side, as `render` lays them out."""
    image = Image.new("RGB", (110 * pages + 10, 160), (240, 240, 240))
    draw = ImageDraw.Draw(image)
    for index in range(pages):
        draw.rectangle((10 + index * 110, 10, 110 + index * 110, 150), fill=(255, 255, 255))
    return _png(image)
