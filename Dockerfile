FROM python:3.13-slim

RUN apt-get update && apt-get install -y \
    gcc libpq-dev curl git \
    && rm -rf /var/lib/apt/lists/*

# Install uv (fast dependency resolver — handles version conflicts pip can't)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency definition (uv.lock used if present for exact reproducible builds)
COPY pyproject.toml uv.lock* ./

# Install all dependencies into .venv
RUN uv sync --no-dev

# Add venv to PATH so python/celery/playwright commands work without activation
ENV PATH="/app/.venv/bin:$PATH"

# Install Playwright browser
RUN playwright install chromium --with-deps

COPY authapi/ ./authapi/
COPY linkedin/ ./linkedin/
COPY scripts/ ./authapi/scripts/
COPY profile.jpg ./authapi/profile.jpg
# Install the local linkedin_scraper package
RUN pip install --no-cache-dir ./linkedin/

COPY docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

WORKDIR /app/authapi
ENTRYPOINT ["/entrypoint.sh"]
