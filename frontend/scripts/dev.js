// Starts the backend and the frontend together, and stops both when one stops or on Ctrl+C.
//
//   npm run dev            the real backend, on the data folder of INNERGAMES_DATA_DIR
//   npm run dev:fixtures   the fixture runs, with fake sessions that cost nothing
//
// Ports: INNERGAMES_API_PORT (default 8000) and INNERGAMES_WEB_PORT (default 5173).
// With --fixtures the data folder is INNERGAMES_DATA_DIR, or frontend/.fixture-data when unset.

import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const BACKEND = fileURLToPath(new URL('../../backend', import.meta.url));
const FRONTEND = fileURLToPath(new URL('..', import.meta.url));
const VITE = fileURLToPath(new URL('../node_modules/vite/bin/vite.js', import.meta.url));

const isFixtures = process.argv.includes('--fixtures');
const apiPort = process.env.INNERGAMES_API_PORT ?? '8000';
const env = { ...process.env };
if (isFixtures) {
  const dataDir =
    env.INNERGAMES_DATA_DIR ?? fileURLToPath(new URL('../.fixture-data', import.meta.url));
  env.INNERGAMES_DATA_DIR = dataDir;
  makeFixtureRuns(dataDir);
}

const app = isFixtures
  ? ['--factory', 'tests.fixture_runs.server:create_fixture_app']
  : ['app.main:app'];
const uvicorn = ['run', '--frozen', 'uvicorn', ...app, '--host', '127.0.0.1', '--port', apiPort];
const children = [
  spawn('uv', uvicorn, { cwd: BACKEND, env, stdio: 'inherit' }),
  spawn(process.execPath, [VITE], { cwd: FRONTEND, env, stdio: 'inherit' }),
];

/**
 * Stops every child, then exits with the code of the first one that stopped.
 * @param {number | null} code
 */
function stopAll(code) {
  for (const child of children) if (child.exitCode === null) child.kill('SIGTERM');
  process.exitCode = code ?? 1;
}
for (const child of children) child.on('exit', (code) => stopAll(code));
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => stopAll(0));

/**
 * Writes the fixture runs again, so a run that a fake session changed is back as it was.
 * @param {string} dataDir
 */
function makeFixtureRuns(dataDir) {
  const make = ['run', '--frozen', 'python', '-m', 'tests.fixture_runs.make', dataDir];
  const result = spawnSync('uv', make, { cwd: BACKEND, stdio: 'inherit' });
  if (result.status !== 0) process.exit(result.status ?? 1);
}
