ARG NODE=node:22-alpine
ARG NGINX=nginx:1.28-alpine
FROM ${NODE} AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM ${NGINX}
COPY ops/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dist /usr/share/nginx/html
USER 101
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD ["nginx", "-t", "-q"]
CMD ["nginx", "-g", "daemon off;"]
