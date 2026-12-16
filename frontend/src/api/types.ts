/** Names for the generated types of the API (`schema.ts`). Add a name here when a screen needs it. */
import type { components } from './schema';

type Schemas = components['schemas'];

export type RunStatus = Schemas['RunStatus'];
export type RunState = RunStatus['state'];
export type RunPhase = RunStatus['phase'];
export type Checkpoint = NonNullable<RunStatus['checkpoint']>;
export type RunEvent = Schemas['RunEvent'];
export type ReplayFrame = Schemas['ReplayFrame'];
export type ActivityFeed = Schemas['ActivityFeed'];
export type LogEntry = Schemas['LogEntry'];
export type Round = Schemas['Round'];
export type Design = Schemas['Design'];
export type Region = Schemas['Region'];
export type Flag = Schemas['Flag'];
export type Kind = Schemas['Kind'];

export type Headline = Schemas['Headline'];
export type Playtime = Schemas['Playtime'];
export type Outcome = Schemas['Outcome'];
export type HeadlineResult = Schemas['HeadlineResult'];

export type ComponentsFile = Schemas['ComponentsFile'];
export type ComponentsResult = Schemas['ComponentsResult'];
export type DesignerQuestionsResult = Schemas['DesignerQuestionsResult'];
export type MissingNumbersResult = Schemas['MissingNumbersResult'];

/**
 * What a person sends at checkpoint B. The backend reads this body itself, so its OpenAPI
 * description does not have it: `CheckpointBBody` in `backend/app/extraction/api.py`.
 */
export type CheckpointBSteering = {
  /** The kit's format: `analysis-pipeline/templates/01_timings.template.json`. */
  timings?: Record<string, unknown>;
  focus?: Record<string, unknown>;
  answers?: string[];
  note?: string;
};
