# Production image using Next.js standalone output (~150 MB instead of the full node_modules).
#   docker build --build-context knowledge=api/knowledge -t portfolio-web web
#   docker run -p 3000:3000 portfolio-web

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
# Rewrites are baked in at build time. Leave API_URL empty when an ingress routes /api to the backend
# (as in k3s), or set it to proxy through Next, e.g. --build-arg API_URL=http://api:8000
ARG API_URL=""
ENV API_URL=$API_URL NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# The resume page is built from the chatbot's notes, which sit outside this folder
COPY --from=knowledge . /api/knowledge
RUN npm run build

FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN adduser -D -u 10001 web
COPY --from=build /app/public ./public
COPY --from=build --chown=web /app/.next/standalone ./
COPY --from=build --chown=web /app/.next/static ./.next/static
USER web
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:3000/ >/dev/null || exit 1
CMD ["node", "server.js"]
