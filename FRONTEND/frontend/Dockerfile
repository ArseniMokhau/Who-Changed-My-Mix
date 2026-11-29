# One stage: `next start` reads next.config.ts, which needs the TypeScript dev dependency.
FROM node:24-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Inlined into the browser bundle at build time: the address the browser uses to reach the API.
ARG NEXT_PUBLIC_API_URL=http://localhost:3000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build
ENV NODE_ENV=production
EXPOSE 3001
CMD ["npx", "next", "start", "-p", "3001"]
