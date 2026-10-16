# ---- Auscula web (build + nginx) ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/templates/default.conf.tmpl
# Bake the API upstream into the config at container start. A static
# proxy_pass (no nginx variables) means nginx resolves the upstream at
# startup — valid config, no resolver needed, works on any cloud.
CMD ["/bin/sh", "-c", "sed -i \"s|__API_UPSTREAM__|${API_UPSTREAM:-http://api:8000}|g\" /etc/nginx/templates/default.conf.tmpl && cp /etc/nginx/templates/default.conf.tmpl /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'"]
EXPOSE 80
