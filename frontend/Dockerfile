# ---- Stage 1: build do SPA (Vite) ----
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
# Mesma origem (Nginx faz proxy de /api): URL da API relativa. Sem IP fixo no bundle.
ENV VITE_API_URL=""
RUN npm run build

# ---- Stage 2: runtime (Nginx serve o build + reverse-proxy p/ o backend) ----
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 5173

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD wget -q -T5 -O /dev/null http://localhost:5173/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
