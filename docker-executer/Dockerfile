# ============================= base =============================
FROM python:3.13 as base

WORKDIR /app

COPY requirements.txt .

RUN pip install --prefix=/install -r requirements.txt

# ============================= test =============================
from base as test

WORKDIR /app
COPY --from=base /install /usr/local
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY . .

ENTRYPOINT ["pytest"]

# ========================= development =========================
from base as development

WORKDIR /app
COPY --from=base /install /usr/local
COPY . .

ENTRYPOINT ["python", "worker.py"]

# ========================= production =========================
from python:3.13-slim as production

WORKDIR /app
COPY --from=base /install /usr/local
COPY . .

# The release this image is built for, see version.sh.
ARG VERSION=dev
ENV PLAYHUB_VERSION=$VERSION

ENTRYPOINT ["python", "worker.py"]
