import { useRouteError } from 'react-router';
import { describeError } from '../api/errorWords';
import { ErrorState } from '../components/ErrorState';

/** A screen that threw while it rendered. Shown in place of the whole app. */
export function CrashScreen() {
  const error = useRouteError();
  return (
    <main className="main">
      <ErrorState
        words={describeError(error)}
        onRetry={() => {
          window.location.reload();
        }}
      />
    </main>
  );
}
