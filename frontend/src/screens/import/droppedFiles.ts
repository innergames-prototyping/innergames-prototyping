/**
 * The files of a drop or a folder picker, with the files inside dropped folders. Hidden files in
 * a folder (`.DS_Store`, `.git`) are left out: the designer did not choose them.
 */

/** The files of a drop. Call it in the drop handler itself: the items are gone after it. */
export function filesFromDrop(data: DataTransfer): Promise<File[]> {
  const items = Array.from(data.items).filter((item) => item.kind === 'file');
  // Without items (an old browser, a test), a drop gives its files, but no folders.
  if (items.length === 0) return Promise.resolve(Array.from(data.files));
  // An item without an entry, such as a file a page made, is taken as a file.
  const dropped = items.map((item) => entryOf(item) ?? item.getAsFile());
  return filesFromEntries(dropped.filter((each) => each !== null));
}

/** The files of dropped entries. The files of a folder come in the order of their paths. */
export async function filesFromEntries(entries: (FileSystemEntry | File)[]): Promise<File[]> {
  const perEntry = await Promise.all(
    entries.map(async (entry) => {
      if (entry instanceof File) return [entry];
      if (!isFolder(entry)) return [await readFile(entry as FileSystemFileEntry)];
      const found = await filesInFolder(entry);
      found.sort((a, b) => a.path.localeCompare(b.path));
      return found.map(({ file }) => file);
    }),
  );
  return perEntry.flat();
}

/** The files of `<input webkitdirectory>`, without the hidden ones. */
export function filesFromFolderPicker(files: File[]): File[] {
  return files.filter((file) => !file.webkitRelativePath.split('/').some(isHidden));
}

type FoundFile = { path: string; file: File };

async function filesInFolder(folder: FileSystemDirectoryEntry): Promise<FoundFile[]> {
  const children = (await readAllEntries(folder)).filter((entry) => !isHidden(entry.name));
  const found = await Promise.all(
    children.map(async (entry): Promise<FoundFile[]> => {
      if (isFolder(entry)) return filesInFolder(entry);
      return [{ path: entry.fullPath, file: await readFile(entry as FileSystemFileEntry) }];
    }),
  );
  return found.flat();
}

/** A folder reader gives its entries in batches (Chromium: 100), until a batch is empty. */
async function readAllEntries(folder: FileSystemDirectoryEntry): Promise<FileSystemEntry[]> {
  const reader = folder.createReader();
  const all: FileSystemEntry[] = [];
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) => {
      reader.readEntries(resolve, reject);
    });
    if (batch.length === 0) return all;
    all.push(...batch);
  }
}

function entryOf(item: DataTransferItem): FileSystemEntry | null {
  return typeof item.webkitGetAsEntry === 'function' ? item.webkitGetAsEntry() : null;
}

function readFile(entry: FileSystemFileEntry): Promise<File> {
  return new Promise((resolve, reject) => {
    entry.file(resolve, reject);
  });
}

function isFolder(entry: FileSystemEntry): entry is FileSystemDirectoryEntry {
  return entry.isDirectory;
}

function isHidden(name: string): boolean {
  return name.startsWith('.');
}
