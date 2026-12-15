import type { NextConfig } from "next";

/*
  The backend has no CORS middleware (checked in backend/app/main.py on
  branch `staging`). Rather than ask for a change to someone else's code, the
  dev server proxies /api/v1 to the backend. The browser then sees one origin,
  so no CORS header is needed and nothing in the backend changes.

  The backend runs on 127.0.0.1:8000 (backend/README.md). Override with
  BACKEND_ORIGIN if it is started elsewhere.
*/
const backendOrigin = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  /* The dev overlay badge sits on top of the page and lands in the middle of
     a full page screenshot, which makes it harder to compare against Figma.
     It only affects the dev server. */
  devIndicators: false,

  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendOrigin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
