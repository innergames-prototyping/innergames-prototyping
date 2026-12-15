import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { Button } from '../../components/Button';
import { classNames } from '../../components/classNames';
import { ACCEPTED_SHORT, PICKER_ACCEPT } from './acceptedFiles';
import { filesFromDrop, filesFromFolderPicker } from './droppedFiles';

type AddFiles = (files: Promise<File[]>) => void;

/** Where the designer drops files or folders, or picks them. */
export function Dropzone({ onAdd }: { onAdd: AddFiles }) {
  const [isOver, setIsOver] = useState(false);
  useEffect(keepDropsOffThePage, []);

  function dragOver(event: DragEvent) {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'copy';
    setIsOver(true);
  }

  return (
    <div
      className={classNames('dropzone', isOver && 'is-over')}
      onDragEnter={dragOver}
      onDragOver={dragOver}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsOver(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setIsOver(false);
        onAdd(filesFromDrop(event.dataTransfer));
      }}
    >
      <div className="thumb" aria-hidden="true" />
      <p className="dropzone-title">Drag game files here</p>
      <p className="muted">{ACCEPTED_SHORT}</p>
      <Pickers onAdd={onAdd} />
    </div>
  );
}

/** A file dropped next to the zone would open in the tab, and the added files would be lost. */
function keepDropsOffThePage() {
  const ignore = (event: globalThis.DragEvent) => {
    event.preventDefault();
  };
  window.addEventListener('dragover', ignore);
  window.addEventListener('drop', ignore);
  return () => {
    window.removeEventListener('dragover', ignore);
    window.removeEventListener('drop', ignore);
  };
}

/** A picker for files and one for a folder, for a designer who does not drag. */
function Pickers({ onAdd }: { onAdd: AddFiles }) {
  const filePicker = useRef<HTMLInputElement>(null);
  const folderPicker = useRef<HTMLInputElement>(null);

  function pick(event: ChangeEvent<HTMLInputElement>, choose = (files: File[]) => files) {
    onAdd(Promise.resolve(choose(Array.from(event.currentTarget.files ?? []))));
    // The same file can be picked again after it was removed.
    event.currentTarget.value = '';
  }

  return (
    <div className="row">
      <Button onClick={() => filePicker.current?.click()}>Choose files</Button>
      <Button onClick={() => folderPicker.current?.click()}>Choose a folder</Button>
      <input
        ref={filePicker}
        type="file"
        multiple
        accept={PICKER_ACCEPT}
        hidden
        aria-label="Choose files"
        onChange={(event) => {
          pick(event);
        }}
      />
      <input
        ref={(input) => {
          folderPicker.current = input;
          if (input) input.webkitdirectory = true;
        }}
        type="file"
        hidden
        aria-label="Choose a folder"
        onChange={(event) => {
          pick(event, filesFromFolderPicker);
        }}
      />
    </div>
  );
}
