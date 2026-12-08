# Stage 1: Build the Vite + React TypeScript application
FROM node:22-alpine AS build

WORKDIR /app

# Same pnpm as the lockfile; pnpm-workspace.yaml allows esbuild's install script.
RUN npm install -g pnpm@11.10.0

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./

RUN pnpm install --frozen-lockfile

COPY . .

RUN pnpm build

# Stage 2: Serve statically via Nginx with SPA routing support
FROM nginx:alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
