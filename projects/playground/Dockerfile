FROM python:3.11-slim@sha256:9e1912aab0a30bbd9488eb79063f68f42a68ab0946cbe98fecf197fe5b085506

COPY --from=ghcr.io/astral-sh/uv:0.7.8 /uv /uvx /usr/local/bin/

WORKDIR /app

COPY projects/playground/pyproject.toml ./pyproject.toml
COPY uv.lock ./uv.lock

RUN uv sync --frozen --no-default-groups --no-install-project

COPY components/langfuse_k8s/settings langfuse_k8s/settings
COPY components/langfuse_k8s/langfuse langfuse_k8s/langfuse
COPY components/langfuse_k8s/litellm langfuse_k8s/litellm
COPY components/langfuse_k8s/openai langfuse_k8s/openai
COPY components/langfuse_k8s/gcp langfuse_k8s/gcp
COPY bases/langfuse_k8s/playground langfuse_k8s/playground

EXPOSE 8080

ENV PATH="/app/.venv/bin:$PATH"

CMD ["python", "-m", "langfuse_k8s.playground.main"]
