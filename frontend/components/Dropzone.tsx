"use client";

import { useRef, useState } from "react";
import type { ChangeEvent, DragEvent as ReactDragEvent } from "react";
import { buttonClassName } from "./Button";
import styles from "./Dropzone.module.css";

/*
  The file drop area, from the Figma component "V5 / Dropzone" (node
  451:198), placed on the saved games and import screens.

  The whole thing is a <label> for one hidden <input type="file">. That is
  the only way to open a file picker without JavaScript, and it means the
  control works by keyboard with nothing extra: the input is the focusable
  element, and the dashed box lights up when the input has focus.

  "Choose files" is a second <label> for the same input. One input, two ways
  to reach it. It is a label and not a button because a button cannot open a
  file picker on its own, and because putting a real button inside a label is
  not valid HTML.

  Step 7 adds two things. The box now hands the files it is given to the
  screen through onFiles, and it draws the Figma drag over state while files
  are held over it: a solid darker orange outline and a yellow wash, which is
  the palette rule that yellow is a fill behind dark text and never a line.

  Drag and drop is an extra way in, not the only way. Everything it does can
  also be done with the keyboard through the same file input, which is why
  there is no keyboard equivalent of dragging to write.
*/

interface DropzoneProps {
  inputId: string;
  title: string;
  hint: string;
  /*
    The button and the line of text under the box.

    Both optional, because Version 5 does not always draw them. The saved
    games frame puts a Choose files button under the box (node 452:235); the
    import frame, node 453:216, is the dashed box on its own and nothing
    else. Leaving them out costs a keyboard user nothing, because the box is
    a label for the file input and the input is what takes focus, so the
    control is reachable either way.
  */
  chooseLabel?: string;
  dragHint?: string;
  /*
    Shown in place of the title while files are held over the box. The
    wording is Figma's own, on the drag over variant, node 451:192.
  */
  dragTitle?: string;
  accept?: string;
  /*
    Called with the files the designer picked or dropped.

    Optional on purpose. The saved games screen draws this box but has
    nowhere to put files yet, and a box that silently swallows a drop would
    be worse than one that plainly does nothing. With no onFiles, no drag
    handlers are attached at all, so the browser behaves as it normally does.
  */
  onFiles?: (files: File[]) => void;
}

export function Dropzone({
  inputId,
  title,
  hint,
  chooseLabel,
  dragHint,
  dragTitle = "Release to add the files",
  accept,
  onFiles,
}: DropzoneProps) {
  const [isDragOver, setIsDragOver] = useState(false);

  /*
    dragenter and dragleave also fire as the pointer crosses the icon tile and
    the two lines of text inside the box, so a plain true or false would
    flicker every time. Counting how many times the pointer has entered and
    left is the usual fix: the box has really been left only when the count
    is back to zero.
  */
  const depth = useRef(0);

  const accepts = onFiles !== undefined;

  function handleDragEnter(event: ReactDragEvent<HTMLLabelElement>) {
    event.preventDefault();
    depth.current += 1;
    setIsDragOver(true);
  }

  function handleDragOver(event: ReactDragEvent<HTMLLabelElement>) {
    /*
      Without this the browser refuses the drop and opens the file in the tab
      instead, which throws the page away.
    */
    event.preventDefault();
  }

  function handleDragLeave() {
    depth.current -= 1;
    if (depth.current <= 0) {
      depth.current = 0;
      setIsDragOver(false);
    }
  }

  function handleDrop(event: ReactDragEvent<HTMLLabelElement>) {
    event.preventDefault();
    depth.current = 0;
    setIsDragOver(false);
    onFiles?.(Array.from(event.dataTransfer.files));
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    onFiles?.(Array.from(event.target.files ?? []));
    /*
      Clear the input afterwards. A file input only fires change when its
      value changes, so without this, removing a file and then choosing the
      same one again would do nothing at all.
    */
    event.target.value = "";
  }

  const dragHandlers = accepts
    ? {
        onDragEnter: handleDragEnter,
        onDragOver: handleDragOver,
        onDragLeave: handleDragLeave,
        onDrop: handleDrop,
      }
    : {};

  return (
    <div className={styles.wrap}>
      <input
        className={styles.input}
        id={inputId}
        type="file"
        multiple
        accept={accept}
        onChange={accepts ? handleChange : undefined}
      />

      <label
        className={`${styles.zone} ${isDragOver ? styles.dragOver : ""}`}
        htmlFor={inputId}
        {...dragHandlers}
      >
        <span className={styles.tile} aria-hidden="true" />
        <span className={styles.title}>{isDragOver ? dragTitle : title}</span>
        <span className={styles.hint}>{hint}</span>
      </label>

      {chooseLabel || dragHint ? (
        <div className={styles.actions}>
          {chooseLabel ? (
            <label className={buttonClassName("primary")} htmlFor={inputId}>
              {chooseLabel}
            </label>
          ) : null}
          {dragHint ? <p className={styles.dragHint}>{dragHint}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
