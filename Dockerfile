FROM python:3.12-slim

ENV TZ="Europe/London" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER root

RUN apt-get update -qq \
    && apt-get install -qqy --no-install-recommends \
    curl \
    unzip \
    ca-certificates \
    openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/*

RUN curl -sSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip" \
    && unzip -q awscliv2.zip \
    && ./aws/install \
    && rm -rf awscliv2.zip aws

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x ./entrypoint.sh ./bin/publish-tests.sh

ENTRYPOINT [ "./entrypoint.sh" ]

# For Apple Silicon / M1+ local builds, pass --platform=linux/amd64 when needed.