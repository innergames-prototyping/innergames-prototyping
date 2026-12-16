/** The files the designer added, each with why InnerGames can't use it, if it can't. */
import { useRef, useState } from 'react';
import { whyRefused } from './acceptedFiles';

/** One added file. `problem` says why it can't be used. */
export type AddedFile = { id: number; file: File; problem?: string; isRefusedType: boolean };

// The backend keeps one file per name, so a second file with the name would be lost.
export const SAME_NAME = 'Another file has this name. Rename one of them and add it again.';

type Checked = { id: number; file: File; refusal?: string };

export type AddedFiles = {
  files: AddedFile[];
  /** Files are being read or checked, so the list is not complete yet. */
  isAdding: boolean;
  /** Takes the files of a drop or a picker. The exact same file is added once. */
  add: (gathered: Promise<File[]>) => Promise<void>;
  remove: (id: number) => void;
};

export function useAddedFiles(): AddedFiles {
  const [checked, setChecked] = useState<Checked[]>([]);
  const [adding, setAdding] = useState(0);
  const nextId = useRef(0);

  async function add(gathered: Promise<File[]>) {
    setAdding((count) => count + 1);
    try {
      const found = await Promise.all(
        (await gathered).map(async (file) => ({ file, refusal: await whyRefused(file) })),
      );
      setChecked((current) => {
        const kept = [...current];
        for (const { file, refusal } of found) {
          if (kept.some((added) => isSameFile(added.file, file))) continue;
          kept.push({ id: nextId.current++, file, refusal });
        }
        return kept;
      });
    } finally {
      setAdding((count) => count - 1);
    }
  }

  function remove(id: number) {
    setChecked((current) => current.filter((added) => added.id !== id));
  }

  return { files: withProblems(checked), isAdding: adding > 0, add, remove };
}

/** A file with the name of an earlier one is a problem until one of them is removed. */
function withProblems(checked: Checked[]): AddedFile[] {
  return checked.map(({ id, file, refusal }, index) => {
    const isNameTaken = checked.slice(0, index).some((earlier) => earlier.file.name === file.name);
    return {
      id,
      file,
      problem: refusal ?? (isNameTaken ? SAME_NAME : undefined),
      isRefusedType: refusal !== undefined,
    };
  });
}

function isSameFile(a: File, b: File): boolean {
  return a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
}
