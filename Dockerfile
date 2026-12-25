# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
# Pinned by digest (multi-arch: amd64 and arm64); Dependabot proposes updates.
FROM docker.io/nginxinc/nginx-unprivileged:stable-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03

COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY LICENSE THIRD_PARTY_NOTICES.md LICENSES /usr/share/licenses/br-dashboard/
COPY web /usr/share/nginx/html
COPY backend /opt/br-dashboard/backend
COPY kiosk /opt/br-dashboard/kiosk

# Release builds pass VERSION=X.Y.Z (the same as in web/version.json); compose.dev.yaml passes "dev".
ARG VERSION=""
USER root
# For the fetcher, which runs from the same image (compose.yaml, ADR 0011).
RUN apk add --no-cache python3
ENV PYTHONPATH=/opt/br-dashboard PYTHONDONTWRITEBYTECODE=1 BRD_DATA_DIR=/data
RUN if [ -n "$VERSION" ]; then \
        printf '{ "version": "%s" }\n' "$VERSION" > /usr/share/nginx/html/version.json; \
    fi
USER nginx

EXPOSE 8000
