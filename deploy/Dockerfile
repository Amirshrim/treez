# Packs the product with everything it needs, so it runs the same on every machine.
# Build it from the main folder, so it can reach backend/ and page/: docker build --file deploy/Dockerfile .
# Each step is a layer. A layer is reused until it, or one above it, changes, so what changes often comes last.
FROM ghcr.io/astral-sh/uv:0.14-python3.12-trixie-slim
WORKDIR /treez

# Install the exact package versions from uv.lock, without the test tools.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

# Run as a normal user, not as root. This user may write only in the data folder, where the videos and the database are.
RUN useradd appuser && mkdir data && chown appuser data
USER appuser

# Copy the backend and the page.
COPY backend ./backend
COPY page ./page

# Start the backend.
CMD [".venv/bin/python", "backend/server.py"]
