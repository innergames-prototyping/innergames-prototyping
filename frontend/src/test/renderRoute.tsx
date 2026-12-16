import { render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { routes } from '../app/routes';

/**
 * Renders the app at an address, with the real routes, shell and run loading. Mock the API first
 * with `mockApi`. Returns the router too, to read where the app went: `router.state.location`.
 */
export function renderRoute(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return { router, ...render(<RouterProvider router={router} />) };
}
