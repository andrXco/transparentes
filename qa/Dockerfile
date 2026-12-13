FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
RUN uv pip install --system --no-cache selenium==4.55.0 locust==2.48.0 cryptography==51.0.1
WORKDIR /qa
COPY *.py ./
