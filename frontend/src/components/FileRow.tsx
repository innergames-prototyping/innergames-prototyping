import { formatFileSize } from '../format/format';
import { Button } from './Button';

type FileRowProps = {
  name: string;
  /** In bytes. */
  size: number;
  /** Why the file cannot be used, in the designer's words. */
  problem?: string;
  onRemove?: () => void;
};

/** A file the designer added, with its size and what is wrong with it. */
export function FileRow({ name, size, problem, onRemove }: FileRowProps) {
  return (
    <div className="file-row">
      <span className="thumb" aria-hidden="true" />
      <div className="grow">
        <p className="strong">{name}</p>
        {problem === undefined ? null : <p className="small alert-text">{problem}</p>}
      </div>
      <span className="small muted num">{formatFileSize(size)}</span>
      {onRemove === undefined ? null : (
        <Button onClick={onRemove} aria-label={`Remove ${name}`}>
          Remove
        </Button>
      )}
    </div>
  );
}
