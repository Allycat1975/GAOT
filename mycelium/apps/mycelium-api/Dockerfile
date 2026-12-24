FROM node:20-bookworm-slim AS build

WORKDIR /workspace
RUN corepack enable

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.base.json turbo.json ./
COPY apps apps
COPY packages packages
COPY schemas schemas
COPY migrations migrations
COPY scripts scripts
RUN pnpm install --frozen-lockfile

RUN pnpm --filter @genesis/mycelium-api build
RUN pnpm deploy --filter @genesis/mycelium-api --prod /out

FROM node:20-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /out/ ./
USER node
EXPOSE 3200
CMD ["node", "dist/main.js"]
