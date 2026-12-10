FROM node:22-alpine

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev

COPY index.js ./

ENV NODE_ENV=production
ENV PIPEGUARD_API_URL=https://api.usepipeguard.com

ENTRYPOINT ["node", "index.js"]
