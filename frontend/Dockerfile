# ============================= base =============================
FROM node:20-alpine as base

WORKDIR /frontend

COPY package.json yarn.lock ./

RUN yarn install

# ============================= test =============================
# Unit and component tests (Vitest), type checks and lint.
from base as test
COPY . .
CMD ["sh", "-c", "yarn lint && yarn tsc -b && yarn test"]

# ========================= e2e =========================
# Browser tests (Playwright) against a fake API. Its own image: the browsers
# need glibc, and the version must match @playwright/test in package.json.
FROM mcr.microsoft.com/playwright:v1.49.0-noble as e2e
WORKDIR /frontend
RUN npm install -g yarn@1.22.22
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile
COPY . .
ENV CI=1
CMD ["yarn", "test:e2e"]

# ========================= development =========================
from base as development
COPY . .

EXPOSE 4201

CMD ["npm", "run", "dev"]


# ========================= production build =========================
from base as prodbuild
COPY . .
RUN npm run build

# ========================= production =========================
from nginx:alpine as production

# Where /api is proxied to. Unused where something in front routes /api itself.
ENV API_UPSTREAM=http://api:8000
# Have the image's entrypoint fill in nginx/default.conf.template: the DNS
# server from /etc/resolv.conf, and no variables other than these two.
ENV NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
ENV NGINX_ENVSUBST_FILTER=^(API_UPSTREAM|NGINX_LOCAL_RESOLVERS)$

COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=prodbuild /frontend/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
