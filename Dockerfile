# Multi-stage security-hardened Dockerfile for Main Agent Runtime
FROM python:3.12-slim AS builder

WORKDIR /app

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt .

FROM python:3.12-slim AS runtime

# Security: Create dedicated non-root app user
RUN addgroup --gid 1001 appgroup && \
    adduser --uid 1001 --gid 1001 --disabled-password --gecos "" appuser

WORKDIR /app

COPY --from=builder /install /usr/local
COPY --chown=appuser:appgroup crypto_pulse/ crypto_pulse/
COPY --chown=appuser:appgroup SKILL.md README.md ./

RUN mkdir -p logs && chown -R appuser:appgroup logs /app

USER 1001

ENV PYTHONUNBUFFERED=1
ENV MODE=paper

ENTRYPOINT ["python", "-m", "crypto_pulse.cli"]
CMD ["run", "--mode", "paper", "--symbol", "BTCUSDT"]
