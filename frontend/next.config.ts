import type { NextConfig } from "next";

// The browser talks only to this Next.js server; `/api/*` is forwarded to FastAPI. Keeping the
// API same-origin lets the backend's httpOnly session cookie work without cross-site settings.
// Rewrites are resolved at build time, so set BACKEND_URL before `next build`.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

// The end-to-end tests build into their own folder (pointed at the e2e backend) so they never
// overwrite a normal build. That build skips the type check: `npm run typecheck` covers it, and
// tsconfig only includes the route types of the normal `.next` build.
const distDir = process.env.NEXT_DIST_DIR || ".next";

const nextConfig: NextConfig = {
  output: "standalone",
  distDir,
  typescript: { ignoreBuildErrors: distDir !== ".next" },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/:path*` }];
  },
};

export default nextConfig;
