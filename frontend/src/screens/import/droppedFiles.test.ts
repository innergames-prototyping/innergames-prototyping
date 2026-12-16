import { describe, expect, it } from 'vitest';
import { filesFromEntries, filesFromFolderPicker } from './droppedFiles';

function fileEntry(path: string): FileSystemFileEntry {
  const name = path.split('/').pop() ?? path;
  return {
    isFile: true,
    isDirectory: false,
    name,
    fullPath: `/${path}`,
    file: (success: FileCallback) => {
      success(new File(['%PDF-'], name));
    },
  } as unknown as FileSystemFileEntry;
}

/** A folder whose reader gives its entries in batches, as Chromium gives 100 at a time. */
function folderEntry(path: string, batches: FileSystemEntry[][]): FileSystemDirectoryEntry {
  return {
    isFile: false,
    isDirectory: true,
    name: path.split('/').pop() ?? path,
    fullPath: `/${path}`,
    createReader: () => {
      const left = [...batches];
      return {
        readEntries: (success: FileSystemEntriesCallback) => {
          success(left.shift() ?? []);
        },
      };
    },
  } as unknown as FileSystemDirectoryEntry;
}

describe('filesFromEntries', () => {
  it('reads the files of a dropped folder and of the folders inside it', async () => {
    const folder = folderEntry('Game', [
      [
        fileEntry('Game/Rulebook.pdf'),
        folderEntry('Game/Cards', [[fileEntry('Game/Cards/A.pdf')]]),
      ],
      [fileEntry('Game/Tiles.pdf')],
    ]);

    const files = await filesFromEntries([folder, fileEntry('Loose.pdf')]);

    expect(files.map((file) => file.name)).toEqual([
      'A.pdf',
      'Rulebook.pdf',
      'Tiles.pdf',
      'Loose.pdf',
    ]);
  });

  it('leaves out hidden files and folders inside a folder', async () => {
    const folder = folderEntry('Game', [
      [
        fileEntry('Game/.DS_Store'),
        folderEntry('Game/.git', [[fileEntry('Game/.git/HEAD')]]),
        fileEntry('Game/Rulebook.pdf'),
      ],
    ]);

    const files = await filesFromEntries([folder]);

    expect(files.map((file) => file.name)).toEqual(['Rulebook.pdf']);
  });
});

describe('filesFromFolderPicker', () => {
  it('leaves out hidden files and the files in hidden folders', () => {
    const inFolder = (path: string) => {
      const file = new File(['%PDF-'], path.split('/').pop() ?? path);
      Object.defineProperty(file, 'webkitRelativePath', { value: path });
      return file;
    };
    const files = [
      inFolder('Game/Rulebook.pdf'),
      inFolder('Game/.DS_Store'),
      inFolder('Game/.cache/Old.pdf'),
      inFolder('Game/Cards/A.pdf'),
    ];

    expect(filesFromFolderPicker(files).map((file) => file.name)).toEqual([
      'Rulebook.pdf',
      'A.pdf',
    ]);
  });
});
