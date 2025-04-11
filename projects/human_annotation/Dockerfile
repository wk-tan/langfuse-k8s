# Use an official Python runtime as a parent image
FROM python:3.11-slim

WORKDIR /app

RUN apt update -y &&\
    apt upgrade -y &&\
    pip install poetry==1.8.2

COPY pyproject.toml .
COPY poetry.toml .

RUN poetry install --no-root --only main

COPY src/ .

ARG REGION_SUFFIX=_sg
ENV REGION_SUFFIX=${REGION_SUFFIX}

EXPOSE 8080

CMD ["poetry", "run", "python", "app.py"]