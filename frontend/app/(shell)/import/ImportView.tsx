"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Button,
  ButtonLink,
  Dropzone,
  FileList,
  PageHeader,
  StepList,
  TwoColumns,
} from "@/components";
import { RUN_STEPS, startRun } from "@/lib/api";
import type { ChosenFile } from "@/lib/api";
import styles from "./page.module.css";

/*
  Import a game, from Figma node 387:175 (V5 / 02 Import game).

  Where each control goes is taken from the prototype wiring on that frame,
  not guessed:

    Start the review       ON_CLICK NAVIGATE_TO 387:231  V5 / 03 Processing
    Back to saved games    ON_CLICK NAVIGATE_TO 387:112  V5 / 01 Home Empty
    Remove                 hover and press only, no destination

  The dropzone on that frame is also wired to the processing screen. That one
  is a prototype shortcut rather than a design decision: Figma cannot open a
  file picker, so the only way to show what happens next is to jump. Here the
  dropzone opens the picker and fills the list below, which is what the
  "Files added" card on the same frame is for.

  This is a client component. It has to be: the files a designer picks live
  in the browser and never reach a server until Start the review is pressed.

  Nothing is uploaded yet. startRun goes to lib/api, which is still mock
  data, and the whole of step 12 is swapping that one function body.
*/

/*
  One file the designer has picked. The File itself is kept because that is
  what eventually gets sent, and an id is added because two files can have
  the same name and React needs to tell the rows apart.
*/
interface PickedFile {
  id: string;
  file: File;
}

const FILE_INPUT_ID = "import-files";

/* Name and size together. Picking the same file twice should not list it twice. */
function fileKey(file: File): string {
  return `${file.name}:${file.size}`;
}


export default function ImportView() {
  const router = useRouter();
  const [picked, setPicked] = useState<PickedFile[]>([]);
  const [starting, setStarting] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  /*
    A file dropped anywhere but the box would otherwise be opened by the
    browser in this tab, which throws the page away and loses every file
    chosen so far. Missing the box by ten pixels should not cost the lot.
  */
  useEffect(() => {
    function swallow(event: DragEvent) {
      event.preventDefault();
    }
    window.addEventListener("dragover", swallow);
    window.addEventListener("drop", swallow);
    return () => {
      window.removeEventListener("dragover", swallow);
      window.removeEventListener("drop", swallow);
    };
  }, []);

  const addFiles = useCallback(
    (incoming: File[]) => {
      if (incoming.length === 0) return;

      const seen = new Set(picked.map((entry) => fileKey(entry.file)));
      const added: PickedFile[] = [];

      for (const file of incoming) {
        const key = fileKey(file);
        if (seen.has(key)) continue;
        seen.add(key);
        added.push({ id: `${key}:${added.length}:${Date.now()}`, file });
      }

      if (added.length > 0) setPicked([...picked, ...added]);
    },
    [picked],
  );

  function handleRemove(fileId: string) {
    const next = picked.filter((entry) => entry.id !== fileId);
    setPicked(next);

    if (next.length === 0) {
      /*
        The card is about to disappear and the focused button with it. Send
        focus to the file input instead, so somebody on a keyboard lands on
        the dropzone rather than back at the top of the page. The ring only
        shows if they got here by keyboard, which is what :focus-visible is
        for.
      */
      requestAnimationFrame(() => {
        document.getElementById(FILE_INPUT_ID)?.focus();
      });
    }
  }

  async function handleStart() {
    if (picked.length === 0 || starting) return;

    setStarting(true);
    setProblem(null);

    try {
      const status = await startRun(picked.map((entry) => entry.file));
      router.push(`/runs/${status.id}`);
    } catch {
      setStarting(false);
      setProblem("The review could not be started. Try again.");
    }
  }

  const chosen: ChosenFile[] = picked.map((entry) => ({
    id: entry.id,
    name: entry.file.name,
    sizeBytes: entry.file.size,
  }));

  const nothingChosen = picked.length === 0;

  return (
    <>
      <PageHeader
        title="Import a game"
        subtitle="Add the game files, then start the review."
      />

      <TwoColumns
        asideLabel="What happens next"
        aside={
          /*
            The progress tone, not the preview tone, and step one is the one
            being worked on. Version 5 draws it that way on this frame and it
            is right: you are on step one right now, adding the files. The
            saved games screen uses the preview tone instead, because nothing
            has started there yet.
          */
          <StepList
            title="What happens next"
            steps={[...RUN_STEPS]}
            tone="progress"
            current={0}
          />
        }
      >
        <Dropzone
          inputId={FILE_INPUT_ID}
          title="Drag game files here"
          hint="PDF, PNG, JPG or plain text. File types need confirming."
          onFiles={addFiles}
        />

        <FileList title="Files added" files={chosen} onRemove={handleRemove} />

        {/*
          Adding and removing files changes the page silently for anyone who
          cannot see it. This line is never drawn, and says the count every
          time it changes.
        */}
        <p className="visually-hidden" role="status">
          {nothingChosen
            ? "No files added"
            : `${picked.length} ${picked.length === 1 ? "file" : "files"} added`}
        </p>

        <div className={styles.actions}>
          <Button
            kind="primary"
            aria-disabled={nothingChosen || starting}
            onClick={handleStart}
          >
            {starting ? "Starting the review" : "Start the review"}
          </Button>

          <ButtonLink kind="ghost" href="/saved-games">
            Back to saved games
          </ButtonLink>

          {nothingChosen ? (
            <p className={styles.hint}>Add at least one file first.</p>
          ) : null}
        </div>

        {problem ? (
          <p className={styles.problem} role="alert">
            {problem}
          </p>
        ) : null}
      </TwoColumns>
    </>
  );
}
