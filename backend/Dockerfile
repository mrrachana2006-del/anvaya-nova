# Backend Dockerfile — multi-stage for smaller final image
# Build context: repo root (see docker-compose.yml)
FROM python:3.12-slim AS builder

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir --user -r backend/requirements.txt

# Copy backend source code (so backend/ module is at /app/backend/)
COPY backend/ /app/backend/

# Final stage
FROM python:3.12-slim AS runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd --create-home --shell /bin/bash appuser
WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /home/appuser/.local
COPY --from=builder /app /app

# Copy entrypoint script
COPY backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Ensure appuser owns the app directory
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser
ENV PATH="/home/appuser/.local/bin:${PATH}"

# Environment variables (override at runtime)
ENV DATABASE_URL="postgresql+psycopg://anvaya:anvaya@db:5432/anvaya_nova"
ENV DEBUG="false"
ENV SECRET_KEY=""
ENV OGD_API_KEY=""
ENV ALLOW_DEMO_DATA="false"
ENV CORS_ORIGINS="http://localhost:3000,http://localhost:5173"

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

# Entrypoint handles bootstrap/upgrade then starts uvicorn
ENTRYPOINT ["docker-entrypoint.sh"]