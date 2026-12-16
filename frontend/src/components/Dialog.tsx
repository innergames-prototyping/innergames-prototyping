import { useEffect, useId, useRef, type ReactNode } from 'react';

type DialogProps = {
  title: ReactNode;
  /** The buttons. The last one is the main action. */
  actions: ReactNode;
  /** Called on Escape. Show the dialog only while it is open: `{isAsking && <Dialog ... />}`. */
  onClose: () => void;
  children?: ReactNode;
};

/** A modal question, such as "Stop this run?". The page behind it cannot be used. */
export function Dialog({ title, actions, onClose, children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <h2 id={titleId} className="card-title">
        {title}
      </h2>
      <div className="mt-3">{children}</div>
      <div className="row row-end">{actions}</div>
    </dialog>
  );
}
