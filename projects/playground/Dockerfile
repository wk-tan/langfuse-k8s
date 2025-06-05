# Use an official Python runtime as a parent image
FROM python:3.11-slim

ARG WORKDIR=/app
WORKDIR ${WORKDIR}

RUN apt update -y &&\
    apt upgrade -y &&\
    pip install poetry==1.8.2

COPY projects/playground/pyproject.toml ./
COPY projects/playground/poetry.toml ./
RUN poetry install --no-root --only main

RUN mkdir pms

COPY components/langfuse_k8s/settings langfuse_k8s/settings
COPY components/langfuse_k8s/langfuse langfuse_k8s/langfuse
COPY components/langfuse_k8s/gcp langfuse_k8s/gcp

COPY bases/langfuse_k8s/playground langfuse_k8s/playground

RUN mv langfuse_k8s/playground/core.py core.py

EXPOSE 8080

CMD ["poetry", "run", "uvicorn", "core:app", "--host", "0.0.0.0", "--port", "8080"]
