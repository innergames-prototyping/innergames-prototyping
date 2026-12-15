"use client";

import { useState } from "react";
import { FileList } from "@/components";
import type { ChosenFile } from "@/lib/api";

/*
  The files added card, on the component sheet.

  FileList takes an onRemove function, and a function cannot be handed from a
  server component to a client one, so the sheet needs this small client
  wrapper to hold the rows. It earns its keep: the rows really do go when you
  press Remove, which is the only way to see that focus lands on the next
  button rather than falling back to the top of the page.

  Sizes are null here, which is how the card renders an unknown size, and is
  what every number in this prototype is until the backend is wired in.
*/

const SHEET_FILES: ChosenFile[] = [
  { id: "sheet-1", name: "Rulebook", sizeBytes: null },
  { id: "sheet-2", name: "Board image", sizeBytes: null },
  { id: "sheet-3", name: "Card sheet", sizeBytes: null },
];

export function FileListDemo() {
  const [files, setFiles] = useState<ChosenFile[]>(SHEET_FILES);

  return (
    <>
      <FileList
        title="Files added"
        files={files}
        onRemove={(fileId) => setFiles(files.filter((f) => f.id !== fileId))}
      />
      {files.length === 0 ? (
        <button type="button" onClick={() => setFiles(SHEET_FILES)}>
          Put the rows back
        </button>
      ) : null}
    </>
  );
}
