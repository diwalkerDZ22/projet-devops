# Image du frontend Dari : build Vite, puis Nginx qui sert les fichiers et relaie /api vers le backend.
#   docker build -t dari-frontend frontend

FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
COPY packages/auth-kit/package.json packages/auth-kit/
COPY apps/dari/package.json apps/dari/
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.29-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-securite.conf /etc/nginx/snippets/securite.conf
COPY --from=build /app/apps/dari/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1/healthz || exit 1
