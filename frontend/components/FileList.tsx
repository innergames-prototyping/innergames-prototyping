"use client";

import { useEffect, useRef } from "react";
import { Button } from "./Button";
import { formatFileSize } from "@/lib/format";
import type { ChosenFile } from "@/lib/api";
import styles from "./FileList.module.css";

/*
  The "Files added" card on the import screen, from Figma node 453:220.

  It is a list, so it is an <ul>. Three files are three items, and a screen
  reader says "list, three items" before reading them, which is the whole
  point of using the right element.

  Two things here are not in the Figma frame, and both are about the keyboard.

  First, every Remove button reads just "Remove" on screen. Heard one after
  another with nothing else, that is three identical buttons. Each one
  carries the file name as hidden text, so the accessible name is "Remove
  rulebook.pdf" while the visible word stays "Remove".

  Second, pressing Remove destroys the button that was focused. Left alone
  the browser drops focus back to the top of the page, which is a horrible
  place to be returned to. So the index that was removed is remembered and
  focus is moved to the button that took its place, or to the last one if the
  bottom row went.

  The card disappears when there is nothing in it. Figma never draws an empty
  one, because the frame always shows three files.
*/

interface FileListProps {
  title: string;
  files: ChosenFile[];
  onRemove: (fileId: string) => void;
}

export function FileList({ title, files, onRemove }: FileListProps) {
  const listRef = useRef<HTMLUListElement>(null);
  const removedIndex = useRef<number | null>(null);

  useEffect(() => {
    const index = removedIndex.current;
    if (index === null) return;
    removedIndex.current = null;

    const buttons = listRef.current?.querySelectorAll("button");
    if (!buttons || buttons.length === 0) return;
    buttons[Math.min(index, buttons.length - 1)].focus();
  }, [files]);

  if (files.length === 0) return null;

  return (
    <section className={styles.panel} aria-label={title}>
      <h2 className={styles.title}>{title}</h2>

      <ul className={styles.list} ref={listRef}>
        {files.map((file, index) => (
          <li className={styles.row} key={file.id}>
            <span className={styles.tile} aria-hidden="true" />
            <span className={styles.name}>{file.name}</span>
            <span className={styles.size}>{formatFileSize(file.sizeBytes)}</span>
            <Button
              kind="ghost"
              onClick={() => {
                removedIndex.current = index;
                onRemove(file.id);
              }}
            >
              Remove
              <span className="visually-hidden">&nbsp;{file.name}</span>
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
