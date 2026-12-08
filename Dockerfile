FROM python:3.12-slim

ENV TZ="Europe/London" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER root

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        openjdk-17-jre-headless \
        unzip \
    && rm -rf /var/lib/apt/lists/*

ADD https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip awscliv2.zip
RUN unzip -q awscliv2.zip \
    && ./aws/install \
    && rm -rf awscliv2.zip aws

WORKDIR /app

COPY requirements.lock.txt ./
RUN pip install --no-cache-dir --only-binary :all: --require-hashes -r requirements.lock.txt

COPY . .
RUN chmod +x ./entrypoint.sh ./bin/publish-tests.sh

ENTRYPOINT [ "./entrypoint.sh" ]

# For Apple Silicon / M1+ local builds, pass --platform=linux/amd64 when needed.