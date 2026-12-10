# ADR 0007: Publish this quickstart from its own repository

Status: accepted

## Context

The material behind this quickstart was written inside a larger, progressive lab that also carries later-stage material: a demo-platform deployment overlay, extended capabilities, and evidence for them. That larger repository served its own purpose, but it made a poor quickstart: a reader evaluating model access walked through manifests, tests, and documentation for capabilities they would never run, and every lab change put the quickstart's release gates at risk.

## Decision

The quickstart is published from this repository, which contains only what a reader needs to deploy, verify, and remove the gateway:

- the Helm chart in `chart/`, which is the only deployment path;
- the bundled mock backend and the learner UI;
- the Python, Java, and TypeScript clients and the OpenAPI contract they share;
- the offline test suite, the runtime credential test, and the architecture and verification records.

The larger lab keeps its own copy of this material so it remains independently executable. Neither repository depends on the other at build, test, or run time.

## Consequences

- Lab-only vocabulary (progressive stages, quality gates, capability matrices) does not appear here; this repository describes one deployable outcome.
- The Praxis pin and the gateway configuration are duplicated deliberately. A Praxis upgrade must be validated and recorded in both places; the pins are short enough that divergence is visible in review.
- Anything that belongs to a demo platform — provisioning overlays, OAuth-protected access, managed model-access wiring — is out of scope here and stays with the lab.
