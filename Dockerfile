FROM node:22-alpine

WORKDIR /app

# Bağımlılıkları kilitli sürümden kur (tedarik zinciri güvenliği)
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

# Sadece gerekli uygulama dosyasını kopyala
COPY index.js ./

ENV NODE_ENV=production
ENV PIPEGUARD_API_URL=https://api.usepipeguard.com
# Bellek (RAM) sınırı ve DoS koruması
ENV NODE_OPTIONS="--max-old-space-size=256"

# Root yetkisi olmadan (least privilege) çalıştır
USER node

ENTRYPOINT ["node", "index.js"]
