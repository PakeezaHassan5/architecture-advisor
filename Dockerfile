# syntax=docker/dockerfile:1
# Multi stage build: tests run inside the image build so a broken build never ships.
FROM python:3.12-slim AS test
WORKDIR /app
COPY . .
RUN python -m unittest discover -s tests

FROM python:3.12-slim AS runtime
ARG APP_VERSION=1.0.0
ARG GIT_SHA=local
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ADVISOR_HOST=0.0.0.0 \
    ADVISOR_PORT=8000 \
    ADVISOR_DATA_DIR=/data \
    ADVISOR_SECURE_COOKIES=1 \
    APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA}
RUN useradd --create-home --uid 10001 advisor && mkdir -p /data && chown advisor /data
WORKDIR /app
COPY --from=test /app/app.py ./
COPY --from=test /app/backend ./backend
COPY --from=test /app/frontend ./frontend
USER advisor
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=2).status==200 else 1)"
CMD ["python", "app.py"]
