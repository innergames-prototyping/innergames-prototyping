/**
 * The files InnerGames takes, and the words for them. The backend decides what it takes
 * (`refused_files` in `backend/app/extraction/workspace.py`): when it takes more, change this file
 * only. The client checks the same rules, so it can say per file why a file is refused.
 */

/** For the `accept` of the file picker. */
export const PICKER_ACCEPT = '.pdf,application/pdf';

/** Under the title of the drop zone. */
export const ACCEPTED_SHORT = 'PDF files only.';

/** The card "Accepted file types". */
export const ACCEPTED_LONG =
  'PDF files only, several at once. Save photos and Word files as PDF first.';

/** Over the files that are refused. */
export const REFUSED_TEXT =
  'InnerGames reads PDF files only. Remove these files, or save them as PDF and add them again.';

const PDF_START = '%PDF-';
const PHOTO = new Set(['jpg', 'jpeg', 'png', 'heic', 'heif', 'gif', 'webp', 'tif', 'tiff', 'bmp']);
const WORD = new Set(['doc', 'docx']);

/** Why InnerGames can't use the file, in the designer's words, or undefined when it can. */
export async function whyRefused(file: File): Promise<string | undefined> {
  const extension = /\.([^.]+)$/.exec(file.name)?.[1]?.toLowerCase() ?? '';
  if (extension === 'pdf') {
    return (await startsWithPdf(file))
      ? undefined
      : 'Named .pdf, but it is not a PDF inside. Export it as PDF again.';
  }
  if (PHOTO.has(extension)) return 'A photo, not a PDF. Save it as PDF and add it again.';
  if (WORD.has(extension)) return 'A Word file, not a PDF. Save it as PDF and add it again.';
  return 'Not a PDF. Save it as PDF and add it again.';
}

async function startsWithPdf(file: File): Promise<boolean> {
  const start = await file.slice(0, PDF_START.length).arrayBuffer();
  return new TextDecoder('latin1').decode(start) === PDF_START;
}
