# ---- Anima web (Next.js: build + runtime server with /api rewrites) ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/package*.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/.next ./.next
COPY --from=build /app/public ./public
COPY --from=build /app/next.config.mjs ./
# API_UPSTREAM is read at server start by next.config.mjs rewrites
CMD ["sh", "-c", "./node_modules/.bin/next start -p ${PORT:-3000}"]
EXPOSE 3000
