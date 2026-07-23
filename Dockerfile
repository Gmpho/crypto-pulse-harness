FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip install -e .

COPY crypto_pulse/ crypto_pulse/
COPY SKILL.md README.md ./

RUN mkdir -p logs

ENV PYTHONUNBUFFERED=1
ENV MODE=paper

ENTRYPOINT ["python", "-m", "crypto_pulse.cli"]
CMD ["run", "--mode", "paper", "--symbol", "BTCUSDT"]
