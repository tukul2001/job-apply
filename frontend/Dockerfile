# AI Career Agent — frontend (SPA served by nginx with /api proxy)
# Build stage
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --legacy-peer-deps
COPY . .
# Set API base URL for production build (use relative /api/v1 for nginx proxy)
ENV VITE_API_BASE=/api/v1
RUN npm run build

# Runtime stage: nginx serving the SPA
FROM nginx:1.27-alpine
# Remove the default nginx config to avoid duplicate server blocks
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80