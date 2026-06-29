FROM node:20-alpine as build

WORKDIR /app

COPY package.json package-lock.json* ./
# Install dependencies, fallback to npm install if no lockfile
RUN npm install

COPY . .

# Build Vite app
RUN npm run build

# Use Nginx to serve static files
FROM nginx:alpine

COPY --from=build /app/dist /usr/share/nginx/html

# Expose port
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
