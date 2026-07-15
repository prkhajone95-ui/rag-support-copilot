FROM python:3.12-slim

WORKDIR /srv

RUN pip install --no-cache-dir uv

# app/ has no build-system in pyproject.toml (it's run in-place via `uv run`,
# not installed as a package) -- install the backend's runtime deps directly.
RUN uv pip install --system --no-cache \
        "fastapi>=0.115" "uvicorn[standard]>=0.32" "sqlalchemy>=2.0" \
        "pydantic-settings>=2.6" "python-jose[cryptography]>=3.3" "bcrypt>=4.2" \
        "python-multipart>=0.0.12" "anthropic>=0.40" "httpx>=0.27" "python-dotenv>=1.0"

COPY app ./app
COPY api ./api
COPY content ./content

EXPOSE 8000
# Re-seeds on every container start -- fine for a demo, but note that Render's
# free-tier disk is ephemeral, so any data added during a running session
# (new escalations, doc uploads) is lost whenever the container restarts/redeploys.
# Use a Render persistent disk mounted at /srv if you need real persistence.
CMD ["sh", "-c", "python -m app.seed.seed; uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
