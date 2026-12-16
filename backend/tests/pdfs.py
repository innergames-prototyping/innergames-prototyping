"""Real PDFs for tests: the upload check opens every PDF."""

import base64
import io
import struct
import zlib

import pypdfium2 as pdfium
from PIL import Image

PASSWORD_PROTECTED = base64.b64decode(
    "JVBERi0xLjcKJb/3ov4KMSAwIG9iago8PCAvRXh0ZW5zaW9ucyA8PCAvQURCRSA8PCAvQmFzZVZlcnNpb24gLzEuN"
    "yAvRXh0ZW5zaW9uTGV2ZWwgOCA+PiA+PiAvUGFnZXMgMyAwIFIgL1R5cGUgL0NhdGFsb2cgPj4KZW5kb2JqCjIgMCB"
    "vYmoKPDwgL0NyZWF0aW9uRGF0ZSA8NjQxZTRlMjQ3ODkzOGE1ZmQ4OTE5YmJmZGMwYjU0MGMxM2Q1Yjc2ZGIyMjJiM"
    "zM4MDA4ODA0YjY2ZDY3Yzc1YWE1ZTM1YTk1ZDIyYzk4NTkwNmIwNGQzMWI4YWU4MDk2PiAvQ3JlYXRvciA8ZTYyYzJ"
    "jZTQ2NzRmMTcyN2NiOGMwZjVhNTE4ZmMxMGY1ZmJlZGY3NDY0NGVjNTRkN2IzYjJhY2EwZDcxYmU2ZT4gPj4KZW5kb"
    "2JqCjMgMCBvYmoKPDwgL0NvdW50IDEgL0tpZHMgWyA0IDAgUiBdIC9UeXBlIC9QYWdlcyA+PgplbmRvYmoKNCAwIG9"
    "iago8PCAvTWVkaWFCb3ggWyAwIDAgMTAwIDEwMCBdIC9QYXJlbnQgMyAwIFIgL1Jlc291cmNlcyA8PCA+PiAvUm90Y"
    "XRlIDAgL1R5cGUgL1BhZ2UgPj4KZW5kb2JqCjUgMCBvYmoKPDwgL0NGIDw8IC9TdGRDRiA8PCAvQXV0aEV2ZW50IC9"
    "Eb2NPcGVuIC9DRk0gL0FFU1YzIC9MZW5ndGggMzIgPj4gPj4gL0ZpbHRlciAvU3RhbmRhcmQgL0xlbmd0aCAyNTYgL"
    "08gPDNhOWMyYzk2YzZlOWU1YjJkMDNhNzc5NjdjNGExNWZhOGYyNDQyYjg1MWI4ZTI0NWM2NmUxNjM0ODhkMzdmZTQ"
    "0ZjY0YTU1NGI5ODJkMTczMDM2NzIyYzJhMDA2NzkyNT4gL09FIDxjMTYxMTFkMDE0N2Q3NGMwOGE0ZjRiN2NmYWZhY"
    "zA5ZjdjM2VmODgwNTdkMTI4OTNmNTc4NjM0N2VlMWNkYzIzPiAvUCAtNCAvUGVybXMgPDBhZWY5OGI0ZWM1OTA2ZjY"
    "yZmYzOWM1YTU4YjlhOWNhPiAvUiA2IC9TdG1GIC9TdGRDRiAvU3RyRiAvU3RkQ0YgL1UgPDVmYzNmNjExNDU0MGE1Z"
    "GUzZjU3MjUwOWFkOWFkN2VkMzJlZjBmOTQ4NjllNGU4YTViOTQ5ZTA2MGQ4YmViNDJiODFiNDNmNTI5YWI0NTU3NWV"
    "kMDY4Nzk2YjU3NjcwYj4gL1VFIDxiNDNjYTc1MDZlZGQ3ZTNlYTA5Y2U2MWFlOWYwYTY1NGUwNmQyMzc2MTEyODFlO"
    "TIzNGQ1NDUzNTliNzY3ZmYwPiAvViA1ID4+CmVuZG9iagp4cmVmCjAgNgowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDA"
    "wMDAwMTUgMDAwMDAgbiAKMDAwMDAwMDEzMCAwMDAwMCBuIAowMDAwMDAwMzQwIDAwMDAwIG4gCjAwMDAwMDAzOTkgM"
    "DAwMDAgbiAKMDAwMDAwMDQ5OSAwMDAwMCBuIAp0cmFpbGVyIDw8IC9JbmZvIDIgMCBSIC9Sb290IDEgMCBSIC9TaXp"
    "lIDYgL0lEIFs8ZTU0YjM5YTA1MGI4N2MzZjIyZmUwMzZjYWQ1ZTZiYTY+PGE5ZGQ0MmViNTU3MzNhYmMyNzQ0NTk5Y"
    "TlhNjJhNDc1Pl0gL0VuY3J5cHQgNSAwIFIgPj4Kc3RhcnR4cmVmCjEwNDYKJSVFT0YK"
)
"""One empty page, encrypted by qpdf with the user password `user`."""


def pdf_bytes(pages: int = 1) -> bytes:
    """A PDF with `pages` empty pages: a different number of pages gives different bytes."""
    document = pdfium.PdfDocument.new()
    for _ in range(pages):
        document.new_page(100, 100)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def png(width: int = 600, height: int = 300, orientation: int = 1) -> bytes:
    """A PNG whose left half is transparent and right half is red, with `orientation` as its EXIF
    turn (6: show it turned 90 degrees clockwise)."""
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.paste((255, 0, 0, 255), (width // 2, 0, width, height))
    exif = Image.Exif()
    exif[0x0112] = orientation
    output = io.BytesIO()
    image.save(output, "PNG", exif=exif)
    return output.getvalue()


def image_header(width: int, height: int) -> bytes:
    """The start of a grayscale PNG of `width` by `height` pixels, without pixel data: enough for
    Pillow to read the size, too little to decode."""
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    chunk = b"IHDR" + header
    end = struct.pack(">I", 0) + b"IEND" + _crc(b"IEND")
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", len(header)) + chunk + _crc(chunk) + end


def _crc(chunk: bytes) -> bytes:
    return struct.pack(">I", zlib.crc32(chunk))


def tiff(*frames: tuple[int, int, int]) -> bytes:
    """A multi-page TIFF with one red frame per `(width, height, orientation)`."""
    images = []
    for width, height, orientation in frames:
        image = Image.new("RGB", (width, height), "red")
        image.encoderinfo = {"tiffinfo": {0x0112: orientation}}
        images.append(image)
    output = io.BytesIO()
    images[0].save(output, "TIFF", save_all=True, append_images=images[1:])
    return output.getvalue()
