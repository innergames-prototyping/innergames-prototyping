import { describe, expect, it } from 'vitest';
import { whyRefused } from './acceptedFiles';

const pdf = (name: string) => new File(['%PDF-1.7\n'], name);

describe('whyRefused', () => {
  it('takes a real PDF, whatever the case of its extension', async () => {
    expect(await whyRefused(pdf('Rulebook.pdf'))).toBeUndefined();
    expect(await whyRefused(pdf('CARDS.PDF'))).toBeUndefined();
  });

  it('refuses a file named .pdf that is not a PDF inside', async () => {
    expect(await whyRefused(new File(['<html>'], 'Round cards.pdf'))).toBe(
      'Named .pdf, but it is not a PDF inside. Export it as PDF again.',
    );
    expect(await whyRefused(new File([], 'Empty.pdf'))).toMatch(/not a PDF inside/);
  });

  it('says what a photo, a Word file or another file is', async () => {
    expect(await whyRefused(new File(['x'], 'Room cards photo.jpg'))).toBe(
      'A photo, not a PDF. Save it as PDF and add it again.',
    );
    expect(await whyRefused(new File(['x'], 'Rules.docx'))).toBe(
      'A Word file, not a PDF. Save it as PDF and add it again.',
    );
    expect(await whyRefused(new File(['%PDF-'], 'notes'))).toBe(
      'Not a PDF. Save it as PDF and add it again.',
    );
  });
});
