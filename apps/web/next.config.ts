import type { NextConfig } from "next";

// The browser only ever talks to this origin; /api/* and /health are proxied to the
// ResearchVC API so session cookies are first-party. NOTE: rewrites are resolved when
// the server starts (`next dev` / `next start` / standalone server.js), so set
// RVC_API_URL in the environment of the running web server.
const api = (process.env.RVC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  output: "standalone",
  reactStrictMode: true,
  poweredByHeader: false,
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
