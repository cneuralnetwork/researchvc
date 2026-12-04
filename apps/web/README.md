# ResearchVC web workspace

Next.js (App Router, TypeScript strict) research workspace backed by the ResearchVC API.
The browser talks only to this origin; `/api/*` is proxied to `RVC_API_URL`
(default `http://localhost:8000`) so the session cookie is first-party. Unsafe requests
send the `X-RVC-CSRF` double-submit header.

```bash
npm ci
npm run dev            # http://localhost:3000 (API must be running)
npm run lint && npm run typecheck && npm test
npm run build && npm start
npm run test:e2e       # Playwright; needs API + seeded demo + a running web server
```

E2E defaults: `E2E_BASE_URL=http://localhost:3000`, user `demo@example.org` /
`demo-password-123` (created by `uv run python scripts/seed_demo.py --server http://localhost:8000`).

Layout: `app/[org]/[project]/*` (one route per workspace section), `components/shell`
(sidebar, top bar, command palette, inspector, assistant), `components/ui` (shadcn-style
primitives), `lib/api.ts` (typed client), `lib/*` (pure helpers, unit-tested in `tests/`).
