# Production image (Next.js standalone output).
# Rewrites are compiled at build time, so pass the API URL as a build argument:
#   docker build --build-arg RVC_API_URL=http://api:8000 -t researchvc-web .
# The landing page links to the docs site and source repository only when these are set:
#   --build-arg NEXT_PUBLIC_RVC_DOCS_URL=https://docs.example.org
#   --build-arg NEXT_PUBLIC_RVC_REPO_URL=https://github.com/<org>/<repo>
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
COPY scripts ./scripts
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
ARG RVC_API_URL=http://api:8000
ARG NEXT_PUBLIC_RVC_DOCS_URL=""
ARG NEXT_PUBLIC_RVC_REPO_URL=""
ENV RVC_API_URL=$RVC_API_URL NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_RVC_DOCS_URL=$NEXT_PUBLIC_RVC_DOCS_URL NEXT_PUBLIC_RVC_REPO_URL=$NEXT_PUBLIC_RVC_REPO_URL
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN adduser -S -u 10001 web
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER web
EXPOSE 3000
CMD ["node", "server.js"]
