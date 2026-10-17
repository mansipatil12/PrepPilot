import type { NextConfig } from "next";

// The browser talks only to this Next.js server; `/api/*` is forwarded to FastAPI. Keeping the
// API same-origin lets the backend's httpOnly session cookie work without cross-site settings.
// Rewrites are resolved at build time, so set BACKEND_URL before `next build`.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    // Signed-in pages render only after the browser confirms the session (see AppShell), so
    // Next can't render them while checking for instant navigation and would warn on every
    // one. Only check segments that opt in with `export const instant = true`.
    instantInsights: { validationLevel: "manual-warning" },
  },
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
