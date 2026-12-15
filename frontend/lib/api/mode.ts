/*
  Mock data or the real backend. One flag, in a file of its own.

  Why its own file: the sidebar and the processing screen both ask which
  side they are on, and both are client components. Importing the flag from
  index.ts would drag the whole service boundary, the mock data and the
  fetching code into the browser bundle of every page that renders the
  sidebar, which is all of them. Importing it from here drags one boolean.

  NEXT_PUBLIC_USE_MOCK_DATA=false turns the real calls on. NEXT_PUBLIC_ is
  not decoration: the import screen starts a run from the browser, so the
  browser bundle has to know which side it is on, and only NEXT_PUBLIC_
  variables reach it.

  It defaults to the mock. The backend is a separate service that has to be
  started, and a dashboard showing placeholders is more use to somebody
  opening this cold than one showing an error.
*/
export const USE_MOCK_DATA = process.env.NEXT_PUBLIC_USE_MOCK_DATA !== "false";
