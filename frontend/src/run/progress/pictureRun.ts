import { createContext, useContext } from 'react';
import { fileUrl } from '../../api/runs';

/**
 * The run whose folder has the pictures of the Logbook. A run that reuses a reading has none of
 * its own: its pictures are in the folder of `source_run`.
 */
export const PictureRun = createContext<string>('');

/** The URL of a picture of the Logbook, by its path in the run folder. */
export function usePictureUrl(): (path: string) => string {
  const runId = useContext(PictureRun);
  return (path) => fileUrl(runId, path);
}
