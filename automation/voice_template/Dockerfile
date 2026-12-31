FROM python:3.13-slim-bookworm
WORKDIR /app
RUN useradd --create-home --uid 10001 worker
COPY requirements.txt .
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build-ca.pem,mode=0444 \
    if [ -f /run/secrets/build-ca.pem ]; then bundle=$(mktemp) && trap 'rm -f "$bundle"' EXIT && { cat /etc/ssl/certs/ca-certificates.crt && echo && cat /run/secrets/build-ca.pem; } > "$bundle" && export PIP_CERT="$bundle"; fi && \
    python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY --chown=worker:worker agent.py profile.json ./
COPY --chown=worker:worker voice_runtime/ ./voice_runtime/
USER worker
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build-ca.pem,mode=0444 \
    if [ -f /run/secrets/build-ca.pem ]; then bundle=$(mktemp) && trap 'rm -f "$bundle"' EXIT && { cat /etc/ssl/certs/ca-certificates.crt && echo && cat /run/secrets/build-ca.pem; } > "$bundle" && export SSL_CERT_FILE="$bundle" REQUESTS_CA_BUNDLE="$bundle"; fi && \
    python agent.py download-files
CMD ["python", "agent.py", "start"]
