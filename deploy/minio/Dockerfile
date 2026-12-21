# MinIO built from its official source. MinIO no longer publishes community
# binaries or container images (Docker Hub and Quay refuse pulls), so the
# pinned release tag is compiled here. Server licence: AGPL-3.0 — it runs as a
# separate service and is not linked into Trustara code.
FROM golang:1.24-alpine AS build
ARG MINIO_RELEASE=RELEASE.2025-04-22T22-12-26Z
ENV CGO_ENABLED=0 GOFLAGS=-trimpath GOTOOLCHAIN=auto
RUN go install github.com/minio/minio@${MINIO_RELEASE}

FROM alpine:3.20
RUN apk add --no-cache ca-certificates curl && adduser -D -u 1000 minio && mkdir /data && chown minio /data
COPY --from=build /go/bin/minio /usr/local/bin/minio
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["minio"]
