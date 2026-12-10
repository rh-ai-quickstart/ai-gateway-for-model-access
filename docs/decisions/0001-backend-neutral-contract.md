# ADR 0001: Use a backend-neutral inference contract

Status: accepted

## Context

An approved model may be served by Red Hat OpenShift AI on the same cluster, by a hosted endpoint, or by a managed model-access service. A quickstart that teaches one provider's configuration couples the learning outcome to that provider's infrastructure, and readers whose approved endpoint looks different learn nothing they can reuse.

## Decision

Applications send ordinary OpenAI-compatible chat requests to the gateway Service, naming the approved model. The gateway owns everything provider-specific:

- the upstream endpoint, supplied as `model.endpoint` and `model.port`;
- the upstream credential, supplied as `model.api_key` or `model.existing_secret`;
- the upstream `Host` header and TLS SNI, derived from the endpoint or set with `model.host_header`.

The model name is forwarded unchanged. Clients never receive, hold, or send the upstream credential.

## Consequences

Backend portability becomes testable: the bundled mock backend and a real endpoint satisfy the same contract, so the default install exercises the production configuration. Provisioning details stay out of client code and out of the reader's path. Any provider-specific feature must be isolated behind an explicit, optional value.

Because the model name is forwarded rather than aliased, a backend whose model identifier differs from the approved application-facing name is a configuration change, not a client change.
