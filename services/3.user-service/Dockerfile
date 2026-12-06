FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY services/3.user-service/package*.json ./
RUN npm ci --omit=dev
COPY services/3.user-service/src ./src
USER node
EXPOSE 3001
CMD ["node", "src/index.js"]