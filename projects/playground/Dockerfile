# Use an official Python runtime as a parent image
FROM python:3.11-slim@sha256:9e1912aab0a30bbd9488eb79063f68f42a68ab0946cbe98fecf197fe5b085506

RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends ca-certificates curl 


# Run the installer then remove it
ADD https://astral.sh/uv/0.7.8/install.sh /uv-installer.sh
RUN sh /uv-installer.sh && rm /uv-installer.sh

# Ensure the installed binary is on the `PATH`
ENV PATH="/root/.local/bin/:$PATH"

WORKDIR /app

COPY projects/playground/pyproject.toml ./
COPY uv.lock ./

RUN uv sync --frozen --no-default-groups --no-install-project

COPY components/langfuse_k8s/settings langfuse_k8s/settings
COPY components/langfuse_k8s/langfuse langfuse_k8s/langfuse
COPY components/langfuse_k8s/litellm langfuse_k8s/litellm
COPY components/langfuse_k8s/openai langfuse_k8s/openai
COPY components/langfuse_k8s/gcp langfuse_k8s/gcp

COPY bases/langfuse_k8s/playground langfuse_k8s/playground

EXPOSE 8080

ENV PATH="/app/.venv/bin:$PATH"
CMD ["uv", "run", "--no-project", "python", "-m", "langfuse_k8s.playground.main"]

