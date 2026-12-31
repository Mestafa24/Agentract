FROM node:22-bookworm-slim AS packages
WORKDIR /app/contracts
COPY contracts/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM node:22-bookworm-slim AS ui
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim-bookworm AS solidity
WORKDIR /app/contracts
COPY --from=packages /app/contracts/node_modules ./node_modules
COPY scripts/solc.py /tmp/solc.py
RUN python /tmp/solc.py /usr/local/bin/solc
ENV FOUNDRY_SOLC=/usr/local/bin/solc
COPY contracts/ .
RUN ./node_modules/.bin/forge test --offline

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LAB_ROOT=/lab
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY --from=packages /app/contracts/node_modules/@foundry-rs/anvil-linux-amd64/bin/anvil /usr/local/bin/anvil
COPY --from=solidity /app/contracts/out /app/contracts/out
COPY --from=ui /app/frontend/dist /app/frontend/dist
COPY backend/ backend/
COPY tests/ tests/
RUN python -m pytest -q tests/test_protocol.py
