import path from "node:path";
import type { NextConfig } from "next";

// The browser only ever talks to this origin; /api/* and /health are proxied to the
// ResearchVC API so session cookies are first-party. NOTE: rewrite destinations are
// written into .next/routes-manifest.json by `next build`, so for production/standalone
// builds RVC_API_URL must be set at BUILD time (the Dockerfile takes it as a build arg).
// `next dev` reads it at startup.
const api = (process.env.RVC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  output: "standalone",
  // apps/web is self-contained (own lockfile); keep tracing and Turbopack rooted here.
  outputFileTracingRoot: path.resolve(__dirname),
  turbopack: { root: path.resolve(__dirname) },
  reactStrictMode: true,
  poweredByHeader: false,
  // Do not let `next dev`/`next build` write AGENTS.md files into the app directory.
  agentRules: false,
  experimental: { agentUpgrade: false },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${api}/api/:path*` },
      { source: "/health", destination: `${api}/health` },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "same-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default nextConfig;
