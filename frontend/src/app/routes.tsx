import type { RouteObject } from 'react-router';
import { RunLayout } from '../run/RunLayout';
import { CheckpointAScreen } from '../screens/checkpoint-a/CheckpointAScreen';
import { CheckpointBScreen } from '../screens/checkpoint-b/CheckpointBScreen';
import { ImportScreen } from '../screens/import/ImportScreen';
import { OnboardingScreen } from '../screens/onboarding/OnboardingScreen';
import { ReplayScreen } from '../screens/replay/ReplayScreen';
import { ResultsScreen } from '../screens/results/ResultsScreen';
import { RunScreen } from '../screens/run/RunScreen';
import { SavedGamesScreen } from '../screens/saved-games/SavedGamesScreen';
import { AppShell } from './AppShell';
import { CrashScreen } from './CrashScreen';
import { NotFoundScreen } from './NotFoundScreen';

/** Every screen, by address. `paths.ts` builds the addresses; keep both in step. */
export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    errorElement: <CrashScreen />,
    children: [
      { index: true, element: <OnboardingScreen /> },
      { path: 'games', element: <SavedGamesScreen /> },
      { path: 'import', element: <ImportScreen /> },
      {
        path: 'runs/:runId',
        element: <RunLayout />,
        children: [
          { index: true, element: <RunScreen /> },
          { path: 'replay', element: <ReplayScreen /> },
          { path: 'checkpoint-a/:view?', element: <CheckpointAScreen /> },
          { path: 'checkpoint-b/:view?', element: <CheckpointBScreen /> },
          { path: 'results/:tab?', element: <ResultsScreen /> },
        ],
      },
      { path: '*', element: <NotFoundScreen /> },
    ],
  },
];
