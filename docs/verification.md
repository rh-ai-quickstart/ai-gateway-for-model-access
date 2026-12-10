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

Recorded in this checkout with `python3 -m pytest -q`: **51 passed**.

| Area | Tests | What they establish |
|---|:--:|---|
| `tests/contracts` | 3 | The Python, Java, and TypeScript clients and the OpenAPI contract agree on one request shape, and no client sends an `Authorization` header |
| `tests/infrastructure` | 15 | The chart renders the expected objects; workloads run non-root under `restricted-v2` with a read-only root filesystem; probes use the loopback admin listener; the Secret is referenced rather than inlined; DNS egress includes 5353; gateway egress opens exactly the resolved upstream port; the Helm test pod is governed by its own least-privilege policy; the UI calls only the gateway; a real endpoint drops the mock and the public gateway Route; the UI can be disabled |
| `tests/integration` | 15 | The **rendered** gateway configuration routes `/v1/`, keeps the admin listener on loopback, replaces the caller credential, allows private endpoints only for the mock, and preserves the application-facing contract when a real endpoint is set; the upstream port comes from the URL when it carries one, falls back to 443/80 per scheme when it does not, and is overridable with `model.port`; rendering fails on a non-HTTP endpoint, on embedded credentials, and on a path other than `/v1` |
| `tests/unit` | 3 | The learner UI generates a W3C-shaped `traceparent`, keeps the backend boundary in its diagram text, and sends no `Authorization` header |
| `tests/publication` | 15 | README structure, section order, anchor integrity, title and description limits, complete and consistent tags, required artifacts, pinned images, the Helm test hook, the documented `make` targets, and the absence of material that belongs to the repository this quickstart was split from |

Every deployment assertion runs against the chart's rendered output, not a checked-in copy of the configuration, so a change to `chart/values.yaml` cannot pass without changing what is deployed.

## Chart render checks

- Default install: `helm template` produces **17 objects** — three Deployments (gateway, mock backend, UI), three Services, two ConfigMaps (gateway configuration, mock code), five NetworkPolicies, two Routes, one Secret, and the Helm test Pod.
- Approved endpoint (`model.endpoint` set): **12 objects**. The mock Deployment, Service, ConfigMap, and NetworkPolicy are absent, and so is the gateway Route. The rendered configuration adds the `headers` filter with the upstream `Host` value and `tls.sni` on the backend cluster, and omits `insecure_options`.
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

## On OpenShift, with real model endpoints

The chart was installed from `make deploy` on `rhgaudi3s2` (`https://api.rhgaudi3s2.fm2aihpcsed.com:6443`, OpenShift 5.0.0, one AMD64 node) on 2026-12-10, pointed at a model served from a different namespace.

```bash
make deploy \
  MODEL_ENDPOINT=http://gaudi-qwen3-14b-predictor.cost-aware-inference-demo.svc.cluster.local:8080 \
  MODEL_NAME=gaudi-qwen3-14b \
  ALLOW_PRIVATE_ENDPOINTS=true
```

The backend is vLLM 0.24.0 (RHAI) serving `gaudi-qwen3-14b` on an Intel accelerator: the predictor requests one accelerator resource, and the node advertises eight alongside 288 CPUs. The gateway itself requests only CPU and memory — no accelerator — because it forwards HTTP and never participates in inference. Recorded outcomes:

- The release reached `STATUS: deployed` with the gateway and learner UI Ready; the mock backend and the gateway Route were absent, as designed.
- `make verify-deploy` passed: `SUCCESS: applications reach gaudi-qwen3-14b through the gateway`, with a real completion in the response body.
- **Inference ran on the accelerator, not on CPU.** The predictor held one accelerator resource for the whole run, and its vLLM log shows `Platform plugin hpu is activated` and `Pin memory is not supported on HPU`. The completion therefore came from the accelerator-backed server, reached through the gateway.
- A port-forwarded request carrying `Authorization: Bearer definitely-not-the-key` returned HTTP 200 with the model's answer, and the upstream key did not appear in the gateway logs.
- **Credential replacement was proven directly.** A header-echo backend was put behind the gateway, and a caller sending `Bearer caller-supplied-wrong-secret` produced a backend that received `Bearer validation-only` — the gateway's secret, not the caller's.
- The learner UI Route served HTTP 200 over HTTPS and redirected HTTP with 302; a request from the UI pod itself returned `gaudi-qwen3-14b` through the gateway.
- `make undeploy` followed by `oc delete project ai-gateway` removed every object the release created.

> That Predictor Service is headless, so kube-proxy does no port translation: the endpoint has to carry the container port (`:8080`), not the Service port (80). A headless endpoint advertised on port 80 refuses the connection.

### The same chart against a CPU-served model

A second release, installed the same way from the same chart, fronted a model with no accelerator at all. This is the other half of the backend-neutral claim: the gateway does not know, and cannot care, what the far side runs on.

```bash
make deploy PROJECT=ai-gateway-cpu RELEASE=ai-gateway-cpu \
  MODEL_ENDPOINT=http://qwen25-3b-cpu-predictor.cost-aware-inference-demo.svc.cluster.local:8080 \
  MODEL_NAME=qwen25-3b-cpu \
  ALLOW_PRIVATE_ENDPOINTS=true
```

The backend is vLLM 0.24.0 (RHAI) serving `qwen25-3b-cpu`, whose predictor requests `{"cpu": "32", "memory": "64Gi"}` and no accelerator resource at all. Recorded outcomes:

- `make verify-deploy` passed: `SUCCESS: applications reach qwen25-3b-cpu through the gateway`, with model `qwen25-3b-cpu` and the answer `Hello` in the response body.
- The release rendered the same 12 objects as the first, with the same configuration, differing only in the endpoint, the model name, and the generated names.
- `make undeploy` and `oc delete project ai-gateway-cpu` removed every object the release created.

So the verified surface is one chart, one contract, and two backends that share no hardware.

| Backend exercised | Serving stack | Hardware it used | Result |
|---|---|---|---|
| `gaudi-qwen3-14b` | vLLM 0.24.0 (RHAI) behind KServe | one Intel accelerator | `make verify-deploy` SUCCESS |
| `qwen25-3b-cpu` | vLLM 0.24.0 (RHAI) behind KServe | 32 CPUs, no accelerator | `make verify-deploy` SUCCESS |

**Nothing outside these two rows is claimed.** That cluster carries one accelerator vendor and no hosted endpoint was available, so no other accelerator, serving stack, or external provider was tested. The gateway has no accelerator-specific code — every backend is an HTTP endpoint on `/v1` — but that is a property of the design, not a measurement, and this record does not promote it into one.

### Defects this run found, and the fixes

- **The Helm test pod was denied its own DNS.** The test Pod carries the release's `app.kubernetes.io/part-of` label, which is exactly the `default-deny` selector, so its egress was closed and `curl` failed with exit 6. Fixed with a `test-traffic` policy that allows only name resolution and the gateway on 8080.
- **The gateway's egress policy assumed ports 443 and 80.** A real endpoint on any other port — or any endpoint outside the cluster — would have been silently blocked, because the only egress rule targeted cluster namespaces. The policy now opens the single port resolved from `model.endpoint` or `model.port`.
- **`make deploy` could not set `praxis.allow_private_endpoints`** even though the README instructed users to. `ALLOW_PRIVATE_ENDPOINTS` and `MODEL_PORT` now pass through to Helm.

## On OpenShift, with the pre-split manifests

The Kubernetes manifests this chart replaced were deployed and exercised on OpenShift (Oberon, `https://api.oberon.fm2aihpcsed.com:6443`, project `praxis-ai-gateway`) on 2026-10-12. Recorded outcomes:

- The gateway, mock backend, and learner UI were all Ready under `restricted-v2` on a single AMD64 worker.
- A request carrying a caller-supplied authorization header returned the mock assistant message, and the gateway's credential was absent from the gateway logs.
- The Java, Python, and TypeScript clients each returned that same message through a port-forward.
- The learner UI Route returned HTTP 200 over HTTPS; submitting the form returned status 200, model `approved-model`, a trace identifier, and the mock assistant message.
- Both Routes terminated TLS at the edge and redirected insecure traffic.

The chart itself was installed on a cluster separately, against real model endpoints, and those runs are recorded above.

Two defects found on a different cluster that day are already fixed in the configuration the chart renders: the missing admin listener on `127.0.0.1:9901` (which made every probe fail) and DNS egress that allowed port 53 but not the OpenShift DNS pod port 5353.

## Known limits

- **AMD64 only.** Praxis publishes `linux/amd64` images for releases `0.3.0` through `0.6.0`. There is no ARM image.
- **No public gateway Route with a real endpoint.** The bundled mock's credential has no external value. A Route in front of a real credential needs a downstream authentication and authorization boundary, which this quickstart does not deploy; Praxis upstream assigns client authentication to the deployment.
- **Two live-model runs are recorded, on one cluster, with one serving stack.** They prove the real-endpoint path against vLLM on an Intel accelerator and on CPU only, both behind KServe on `rhgaudi3s2`. No other accelerator vendor was available to test, so the accelerator claim is Intel-only. The deterministic default path remains the bundled mock, which exercises the same gateway configuration and request contract.
- **One upstream per release, and no routing between upstreams.** The rendered configuration contains a single `load_balancer` cluster with a single endpoint, so every request reaches the same backend whatever model name it carries. The chart classifies nothing, selects no pool, and routes nothing by prompt content. Praxis can select an upstream per model (`intelligent_route`, fed by a static or controller-produced routing snapshot) and Kubernetes Gateway API can route across an `InferencePool` with an inference-aware router — this chart configures neither. The test cluster does run the second pattern in `kv-ladder-bench` (a Gateway, an `InferencePool`, and CPU and GPU variants of one model), but its router pods were `Pending` throughout this work, so it could not be exercised even as a pass-through.
- **Prompt-content routing is proven, but not here.** On the same cluster, a separate lab exercise routed a short factual prompt to a CPU-served small model and a proof prompt to a 14B model on an Intel accelerator, selected from request text by a semantic classifier. It was measured in two topologies: a two-stage gateway that runs on a published Praxis image plus one custom classification stage, and a one-hop `model_selection` selector that needs an unpublished Praxis build. Both degrade to a default model when the classifier is unavailable, and neither lets a client pick the model that answers. This quickstart deliberately excludes all of it: the chart stays single-upstream so its verified boundary is unchanged, and the one-hop form has no published Praxis image and still lets a client steer which backend a non-POST request reaches, though that backend only answers `405` and returns no completion. Treat the lab result as evidence the capability exists, not as something this quickstart configures or supports.
- **Praxis is pre-1.0.** The pin is deliberate; treat upgrades as a reviewed change, not a version bump.
