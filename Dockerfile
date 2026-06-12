FROM node:22-alpine

WORKDIR /app

COPY package.json server.js ./
COPY public ./public
# seed buiten het data-volume, zodat ook een bind-mount op /app/data werkt
COPY data/matches-seed.json ./seed/matches-seed.json

# poule-data (accounts, voorspellingen, uitslagen) komt in dit volume
RUN mkdir -p /app/data && chown node:node /app/data
VOLUME /app/data

ENV SEED_FILE=/app/seed/matches-seed.json
ENV PORT=3000
EXPOSE 3000

USER node

CMD ["node", "server.js"]
