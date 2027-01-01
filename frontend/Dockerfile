FROM node:24-alpine

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit

COPY . .

# Where the website finds the backend. It is fixed when the site is built.
ARG BACKEND_URL=http://localhost:8000
RUN BACKEND_URL=$BACKEND_URL npm run build && npm prune --omit=dev && chown -R node .next

USER node
EXPOSE 3000
CMD ["npm", "run", "start"]
