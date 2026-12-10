# Verification record

This record states what has been verified, where, and what has not. It is deliberately explicit about the last part.

## Pinned inputs

| Input | Pin |
|---|---|
| Praxis AI Gateway release | `0.3.0` (the registry publishes `0.3.0`; there is no `v0.3.0` tag) |
| Praxis source commit | `b44360afb4100c5543b1180ac8df16e482978fc8` |
| Praxis AMD64 image manifest | `sha256:ef1f8e216f3428e15bc5953f5938562658edc9232ebfce5f946f05cddd34a0e6` |
| Praxis base image | Alpine (upstream artifact, not UBI, not a Red Hat-supported component) |
| Mock backend base | Red Hat Universal Base Image 9 Python 3.12, tag `9.6` |
| Learner UI image | `quay.io/redhat-gpte/praxis-ai-gateway-ui@sha256:e67615e04af243e2f06d7450f2a1b776c4ac07ebd75c1250a7b7f1f36d694e53` |

## Offline suite

Recorded in this checkout with `python3 -m pytest -q`: **45 passed**.

| Area | Tests | What they establish |
|---|:--:|---|
| `tests/contracts` | 3 | The Python, Java, and TypeScript clients and the OpenAPI contract agree on one request shape, and no client sends an `Authorization` header |
| `tests/infrastructure` | 9 | The chart renders the expected objects; workloads run non-root under `restricted-v2` with a read-only root filesystem; probes use the loopback admin listener; the Secret is referenced rather than inlined; DNS egress includes 5353; the UI calls only the gateway; a real endpoint drops the mock and the public gateway Route; the UI can be disabled |
| `tests/integration` | 15 | The **rendered** gateway configuration routes `/v1/`, keeps the admin listener on loopback, replaces the caller credential, allows private endpoints only for the mock, and preserves the application-facing contract when a real endpoint is set; the upstream port comes from the URL when it carries one, falls back to 443/80 per scheme when it does not, and is overridable with `model.port`; rendering fails on a non-HTTP endpoint, on embedded credentials, and on a path other than `/v1` |
| `tests/unit` | 3 | The learner UI generates a W3C-shaped `traceparent`, keeps the backend boundary in its diagram text, and sends no `Authorization` header |
| `tests/publication` | 15 | README structure, section order, anchor integrity, title and description limits, complete and consistent tags, required artifacts, pinned images, the Helm test hook, the documented `make` targets, and the absence of material that belongs to the repository this quickstart was split from |

Every deployment assertion runs against the chart's rendered output, not a checked-in copy of the configuration, so a change to `chart/values.yaml` cannot pass without changing what is deployed.

## Chart render checks

- Default install: `helm template` produces **16 objects** — three Deployments (gateway, mock backend, UI), three Services, two ConfigMaps (gateway configuration, mock code), four NetworkPolicies, two Routes, one Secret, and the Helm test Pod.
- Approved endpoint (`model.endpoint` set): **11 objects**. The mock Deployment, Service, ConfigMap, and NetworkPolicy are absent, and so is the gateway Route. The rendered configuration adds the `headers` filter with the upstream `Host` value and `tls.sni` on the backend cluster, and omits `insecure_options`.
- The default install's rendered configuration is identical to the configuration that was deployed on OpenShift before the chart existed, apart from the mock backend's Service name.

## Pinned-image configuration validation

The `configuration` job in `.github/workflows/ci.yaml` renders the gateway ConfigMap from the chart, extracts `praxis-ai.yaml`, and runs the pinned Praxis image with `--validate --config`.

**Passed in CI** on 2026-12-10 (run `48624292931`, job `configuration`, 14s): the pinned image accepted the chart's rendered configuration unchanged. The environment used to author these changes has no container runtime, so this was the first execution of the check.

## Container-level credential replacement

`tests/runtime/amd64-e2e.sh` builds the mock backend from `chart/files/mock_server.py`, renders the gateway configuration from the chart, starts both containers on a private network, and sends a chat completion carrying `Authorization: Bearer caller-supplied-wrong-secret`. It then asserts a `200` with the expected response body, and asserts that the gateway's own credential never appears in the gateway logs.

**Passed in CI** on 2026-12-10 (run `48624292931`, job `credential-isolation`, 35s) on `ubuntu-24.04` AMD64. The job built the mock backend from the UBI 9 image, started both containers on a private network, sent the deliberately wrong credential, and reported:

```text
AMD64 E2E: Praxis replaced caller authorization and routed successfully
```

## On OpenShift

The Kubernetes manifests this chart replaced were deployed and exercised on OpenShift (Oberon, `https://api.oberon.fm2aihpcsed.com:6443`, project `praxis-ai-gateway`) on 2026-10-12. Recorded outcomes:

- The gateway, mock backend, and learner UI were all Ready under `restricted-v2` on a single AMD64 worker.
- A request carrying a caller-supplied authorization header returned the mock assistant message, and the gateway's credential was absent from the gateway logs.
- The Java, Python, and TypeScript clients each returned that same message through a port-forward.
- The learner UI Route returned HTTP 200 over HTTPS; submitting the form returned status 200, model `approved-model`, a trace identifier, and the mock assistant message.
- Both Routes terminated TLS at the edge and redirected insecure traffic.

**The Helm chart has not itself been installed on a cluster.** It renders the same objects and the same gateway configuration as that recorded run, and the differences are the generated resource names and the mock backend's Service name. Installing the chart on a cluster is the outstanding check, and `make verify-deploy` plus the credential-isolation curl are the steps that close it.

Two defects found on a different cluster that day are already fixed in the configuration the chart renders: the missing admin listener on `127.0.0.1:9901` (which made every probe fail) and DNS egress that allowed port 53 but not the OpenShift DNS pod port 5353.

## Known limits

- **AMD64 only.** Praxis publishes `linux/amd64` images for releases `0.3.0` through `0.6.0`. There is no ARM image.
- **No public gateway Route with a real endpoint.** The bundled mock's credential has no external value. A Route in front of a real credential needs a downstream authentication and authorization boundary, which this quickstart does not deploy; Praxis upstream assigns client authentication to the deployment.
- **No live-model run is recorded.** The deterministic path uses the bundled mock backend, which exercises the same gateway configuration and the same request contract as a real endpoint.
- **Praxis is pre-1.0.** The pin is deliberate; treat upgrades as a reviewed change, not a version bump.
