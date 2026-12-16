/**
 * The files InnerGames takes, and the words for them. The backend decides what it takes
 * (`refused_files` in `backend/app/extraction/workspace.py`): when it takes more, change this file
 * only. The client checks the same rules, so it can say per file why a file is refused. What the
 * client cannot see (a damaged PDF or image, a character the PDF font lacks) the backend refuses
 * with a 400 that names the file.
 */

/** Under the title of the drop zone. */
export const ACCEPTED_SHORT = 'PDFs, images and text files.';

/** The card "Accepted file types". */
export const ACCEPTED_LONG =
  'PDFs, images and plain-text files, several at once. Save Word files as PDF first.';

/** Over the files that are refused. */
export const REFUSED_TEXT =
  'InnerGames reads PDFs, images and plain-text files. Remove these files, or save them as PDF and add them again.';

const PDF_START = [...'%PDF-'].map((character) => character.charCodeAt(0));
/** The first bytes of the image types cameras, phones and browsers make. */
const IMAGE_STARTS = [
  [0x89, 0x50, 0x4e, 0x47],
  [0xff, 0xd8, 0xff],
  [0x47, 0x49, 0x46, 0x38],
  [0x49, 0x49, 0x2a, 0x00],
  [0x4d, 0x4d, 0x00, 0x2a],
];
/** Image types the backend reads (`IMAGE_FORMATS` in `workspace.py`). Some have no first bytes to
 * test, so the name decides. */
const IMAGE = new Set([
  'apng',
  'avif',
  'bmp',
  'gif',
  'ico',
  'jfif',
  'jpe',
  'jpeg',
  'jpg',
  'pbm',
  'pgm',
  'png',
  'pnm',
  'ppm',
  'psd',
  'qoi',
  'tga',
  'tif',
  'tiff',
  'webp',
]);

/** For the `accept` of the file picker: the image types by name, as `image/*` offers SVG too. */
export const PICKER_ACCEPT = [
  '.pdf',
  'application/pdf',
  ...[...IMAGE].map((extension) => `.${extension}`),
  '.txt',
  '.md',
  'text/plain',
].join(',');

/** PostScript and EPS, as text or with the binary header of a DOS EPS. */
const POSTSCRIPT_STARTS = [
  [...'%!PS'].map((character) => character.charCodeAt(0)),
  [0xc5, 0xd0, 0xd3, 0xc6],
];
/** An SVG is XML text: read as text, the extraction would read its markup instead of the
 * picture. `SVG_START` in `workspace.py` is the same. */
const SVG_START = /^\s*(?:<\?xml[^>]*>\s*)?(?:<!--[\s\S]*?-->\s*|<!DOCTYPE[^>]*>\s*)*<svg[\s/>]/i;
const UNREADABLE_PHOTO = new Set(['heic', 'heif']);
const WORD = new Set(['doc', 'docx']);
/** Enough of a file to tell text from other data, without reading a large file whole. */
const SAMPLE_BYTES = 64 * 1024;

/** Why InnerGames can't use the file, in the designer's words, or undefined when it can. */
export async function whyRefused(file: File): Promise<string | undefined> {
  const extension = /\.([^.]+)$/.exec(file.name)?.[1]?.toLowerCase() ?? '';
  const sample = new Uint8Array(await file.slice(0, SAMPLE_BYTES).arrayBuffer());
  if (startsWith(sample, PDF_START)) return undefined;
  if (POSTSCRIPT_STARTS.some((start) => startsWith(sample, start))) {
    return 'An EPS or PostScript file. Save it as PDF and add it again.';
  }
  const text = utf8Text(sample);
  if (text !== undefined && SVG_START.test(text)) {
    return 'An SVG image. Save it as PNG or PDF and add it again.';
  }
  if (isImage(sample, extension)) return undefined;
  if (extension === 'pdf') return 'Named .pdf, but it is not a PDF inside. Export it as PDF again.';
  if (UNREADABLE_PHOTO.has(extension))
    return 'A HEIC photo. Save it as JPG or PDF and add it again.';
  if (WORD.has(extension)) return 'A Word file. Save it as PDF and add it again.';

  if (text === undefined) {
    return 'Not a PDF, an image or a text file. Save it as PDF and add it again.';
  }
  const isWhole = file.size <= SAMPLE_BYTES;
  if (isWhole && text.trim() === '') {
    return 'An empty text file. Add the text to it and add it again.';
  }
  return undefined;
}

function isImage(sample: Uint8Array, extension: string): boolean {
  if (IMAGE.has(extension)) return true;
  if (IMAGE_STARTS.some((start) => startsWith(sample, start))) return true;
  return isWebp(sample);
}

/** A WebP starts with `RIFF`, four bytes of size, then `WEBP`. */
function isWebp(sample: Uint8Array): boolean {
  const riff = [0x52, 0x49, 0x46, 0x46];
  const webp = [0x57, 0x45, 0x42, 0x50];
  return startsWith(sample, riff) && startsWith(sample.subarray(8), webp);
}

/** The sample as UTF-8 text, or undefined when it is other data. */
function utf8Text(sample: Uint8Array): string | undefined {
  let text: string;
  try {
    // `stream` keeps a character that the end of the sample cuts in two from counting as an error.
    text = new TextDecoder('utf-8', { fatal: true }).decode(sample, { stream: true });
  } catch {
    return undefined;
  }
  return text.includes('\0') ? undefined : text;
}

function startsWith(sample: Uint8Array, start: number[]): boolean {
  return start.every((byte, index) => sample[index] === byte);
}
