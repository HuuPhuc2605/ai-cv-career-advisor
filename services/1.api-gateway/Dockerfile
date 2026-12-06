FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000
COPY services/1.api-gateway/package.json ./
COPY services/1.api-gateway/src ./src
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
