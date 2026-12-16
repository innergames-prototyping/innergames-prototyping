import { describe, expect, it } from 'vitest';
import { PICKER_ACCEPT, whyRefused } from './acceptedFiles';

const pdf = (name: string) => new File(['%PDF-1.7\n'], name);
const PNG_START = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const EPS = '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n';
const SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>';
/** The first bytes of a HEIC photo and of a ZIP, such as a .docx: neither is text. */
const HEIC_START = new Uint8Array([0, 0, 0, 0x18, 0x66, 0x74, 0x79, 0x70, 0x68, 0x65, 0x69, 0x63]);
const ZIP_START = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00, 0x06, 0x00]);
const POSTSCRIPT_REFUSED = 'An EPS or PostScript file. Save it as PDF and add it again.';
const SVG_REFUSED = 'An SVG image. Save it as PNG or PDF and add it again.';

describe('whyRefused', () => {
  it('takes a real PDF, whatever its name', async () => {
    expect(await whyRefused(pdf('Rulebook.pdf'))).toBeUndefined();
    expect(await whyRefused(pdf('CARDS.PDF'))).toBeUndefined();
    expect(await whyRefused(pdf('notes'))).toBeUndefined();
  });

  it('takes an image, by its name or by its contents', async () => {
    expect(await whyRefused(new File(['jpeg'], 'Room cards photo.jpg'))).toBeUndefined();
    expect(await whyRefused(new File(['webp'], 'Board.WEBP'))).toBeUndefined();
    expect(await whyRefused(new File([PNG_START], 'Board.pdf'))).toBeUndefined();
    expect(await whyRefused(new File([PNG_START], 'board'))).toBeUndefined();
  });

  it('takes a UTF-8 text file, whatever its name', async () => {
    expect(await whyRefused(new File(['Shuffle the deck.'], 'Rules.txt'))).toBeUndefined();
    expect(await whyRefused(new File(['# Één kaart per beurt'], 'Rules.md'))).toBeUndefined();
    expect(await whyRefused(new File(['BMW cards are red.'], 'cards'))).toBeUndefined();
    expect(await whyRefused(new File(['Shuffle the deck.'], 'Rules.docx'))).toBeUndefined();
    expect(await whyRefused(new File(['Shuffle the deck.'], 'Board.heic'))).toBeUndefined();
  });

  it('refuses a file named .pdf that is no PDF and no image inside', async () => {
    expect(await whyRefused(new File(['<html>'], 'Round cards.pdf'))).toBe(
      'Named .pdf, but it is not a PDF inside. Export it as PDF again.',
    );
    expect(await whyRefused(new File([], 'Empty.pdf'))).toMatch(/not a PDF inside/);
  });

  it('refuses an empty text file', async () => {
    expect(await whyRefused(new File([' \n\t\n'], 'Rules.txt'))).toBe(
      'An empty text file. Add the text to it and add it again.',
    );
    expect(await whyRefused(new File(['\u00ad\n\u00ad\u00a0'], 'Rules.txt'))).toBe(
      'An empty text file. Add the text to it and add it again.',
    );
    expect(await whyRefused(new File(['\x1c\x1d\x1e\x1f\u0085 '], 'Rules.txt'))).toBe(
      'An empty text file. Add the text to it and add it again.',
    );
  });

  it('says what a HEIC photo, a Word file or another file is', async () => {
    expect(await whyRefused(new File([HEIC_START], 'Room cards photo.HEIC'))).toBe(
      'A HEIC photo. Save it as JPG or PDF and add it again.',
    );
    expect(await whyRefused(new File([ZIP_START], 'Rules.docx'))).toBe(
      'A Word file. Save it as PDF and add it again.',
    );
    expect(await whyRefused(new File([new Uint8Array([0, 1, 2])], 'data.bin'))).toBe(
      'Not a PDF, an image or a text file. Save it as PDF and add it again.',
    );
    expect(await whyRefused(new File([new Uint8Array([0xff, 0xfe, 0x41])], 'Rules.txt'))).toBe(
      'Not a PDF, an image or a text file. Save it as PDF and add it again.',
    );
  });

  it('refuses PostScript and EPS by their contents, whatever their name', async () => {
    expect(await whyRefused(new File([EPS], 'Card.eps'))).toBe(POSTSCRIPT_REFUSED);
    expect(await whyRefused(new File(['%!PS\n'], 'Rules.txt'))).toBe(POSTSCRIPT_REFUSED);
    expect(await whyRefused(new File([EPS], 'Card.png'))).toBe(POSTSCRIPT_REFUSED);
    const dosEps = new Uint8Array([0xc5, 0xd0, 0xd3, 0xc6, 0, 0, 0, 0]);
    expect(await whyRefused(new File([dosEps], 'Card.eps'))).toBe(POSTSCRIPT_REFUSED);
  });

  it('refuses an SVG by its contents, whatever its name', async () => {
    expect(await whyRefused(new File([SVG], 'Card.svg'))).toBe(SVG_REFUSED);
    expect(await whyRefused(new File([SVG], 'Card.png'))).toBe(SVG_REFUSED);
    const declared = `<?xml version="1.0"?>\n<!-- drawn by hand -->\n<!DOCTYPE svg>\n${SVG}`;
    expect(await whyRefused(new File([declared], 'Card.txt'))).toBe(SVG_REFUSED);
    expect(await whyRefused(new File(['\ufeff  <SVG>\n</SVG>'], 'card'))).toBe(SVG_REFUSED);
  });

  it.each([40, 5000])('checks a text of %i comments for SVG in linear time', async (count) => {
    // A regular expression with a comment in a repeated group took over 10 s on 30 comments, and
    // twice as long for each comment more.
    const comments = ` ${'<!---->'.repeat(count)}`;
    const started = performance.now();

    expect(await whyRefused(new File([comments], 'Rules.txt'))).toBe(undefined);
    expect(await whyRefused(new File([comments + SVG], 'Card.txt'))).toBe(SVG_REFUSED);
    expect(performance.now() - started).toBeLessThan(1000);
  });

  it('takes a text that mentions svg', async () => {
    expect(await whyRefused(new File(['Draw each card as an <svg> file.'], 'Rules.txt'))).toBe(
      undefined,
    );
  });
});

describe('PICKER_ACCEPT', () => {
  it('offers the image types InnerGames reads, not every image', () => {
    const offered = PICKER_ACCEPT.split(',');
    expect(offered).toContain('.png');
    expect(offered).toContain('.tiff');
    expect(offered).not.toContain('image/*');
    expect(offered).not.toContain('.svg');
  });
});
