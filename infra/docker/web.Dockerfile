# syntax=docker/dockerfile:1.7
# Static SPA served by nginx, which also reverse-proxies /api and /ws to the backend.
# Build context: apps/frontend, plus the named context "nginxconf" = infra/nginx (see docker-compose.yml)

FROM node:22-slim AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime
COPY --from=build /web/dist /usr/share/nginx/html
COPY --from=nginxconf nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=nginxconf proxy_params.inc /etc/nginx/conf.d/proxy_params.inc
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/nginx-health || exit 1
