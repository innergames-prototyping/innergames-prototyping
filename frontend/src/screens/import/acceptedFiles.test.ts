import { describe, expect, it } from 'vitest';
import { whyRefused } from './acceptedFiles';

const pdf = (name: string) => new File(['%PDF-1.7\n'], name);
const PNG_START = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const EPS = '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n';
const POSTSCRIPT_REFUSED = 'An EPS or PostScript file. Save it as PDF and add it again.';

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
  });

  it('says what a HEIC photo, a Word file or another file is', async () => {
    expect(await whyRefused(new File(['x'], 'Room cards photo.HEIC'))).toBe(
      'A HEIC photo. Save it as JPG or PDF and add it again.',
    );
    expect(await whyRefused(new File(['x'], 'Rules.docx'))).toBe(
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
});
