# ADR 0004: Pin Praxis AI Gateway 0.3.0

Status: accepted

## Context

Praxis AI Gateway is pre-1.0 and its main branch changes frequently. A quickstart that follows the moving default breaks quietly, so every reader needs one reviewed release. The upstream release artifact is an OCI image built on Alpine, and it currently publishes an AMD64 image only.

## Decision

This repository pins Praxis AI Gateway `0.3.0`, source commit `b44360afb4100c5543b1180ac8df16e482978fc8`, and AMD64 image manifest digest `sha256:ef1f8e216f3428e15bc5953f5938562658edc9232ebfce5f946f05cddd34a0e6` in `chart/values.yaml`.

The upstream image is used because it is the project's supported release artifact, runs as a non-root user, and serves its own health endpoint. It is an upstream Alpine image, not a UBI image, and it is not a Red Hat-supported component.

The upstream registry publishes the release under the tag `0.3.0`; there is no `v0.3.0` tag. Documentation uses `0.3.0`, and the chart references the digest rather than the tag.

## Consequences

Target worker nodes must be AMD64. A UBI-based rebuild is a future, separately validated change and must retain upstream licensing and demonstrate behavioural equivalence. Upgrading Praxis requires rerunning the offline suite, the pinned-image configuration validation, and the container-level credential test before this pin changes.
