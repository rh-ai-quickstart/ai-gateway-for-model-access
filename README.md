# Govern AI model access with an AI gateway on OpenShift

Give every application one controlled path to approved models. Deploy Praxis AI Gateway on OpenShift and prove credential isolation from three languages.

## Watch the quickstart

https://github.com/user-attachments/assets/5e764800-ba9a-4603-845c-47caf664046a

[Download the video (MP4)](docs/media/ai-gateway-for-model-access.mp4) · [English captions (WebVTT)](docs/media/ai-gateway-for-model-access.vtt)

## Table of Contents

- [Overview](#overview)
- [Detailed description](#detailed-description)
  - [See it in action](#see-it-in-action)
  - [Architecture diagrams](#architecture-diagrams)
- [Requirements](#requirements)
  - [Minimum hardware requirements](#minimum-hardware-requirements)
  - [Minimum software requirements](#minimum-software-requirements)
  - [Required user permissions](#required-user-permissions)
- [Deploy](#deploy)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Validating the deployment](#validating-the-deployment)
  - [Delete](#delete)
- [Reference](#reference)
- [Technical details](#technical-details)
  - [Repository structure](#repository-structure)
  - [How the gateway configuration is produced](#how-the-gateway-configuration-is-produced)
  - [Additional clients](#additional-clients)
- [Tags](#tags)

## Overview

Every team that adopts a model ends up owning a private copy of the same secret. One application reads an API key from its configuration file, another from a pipeline variable, a third from a notebook, and by the time four teams are in production nobody can say which credential reached which endpoint — or what happens when that key rotates or the model is retired.

This quickstart is for platform and IT operations teams that have approved one or more models for internal use: a media organization giving editorial teams an assistant, an IT services group offering a shared assistant to its delivery teams, a manufacturer rolling one out to plant engineers. You deploy an AI gateway between the applications and the approved model, so the endpoint and the credential live in exactly one place.

After the walkthrough you will have a working request path, a repeatable proof that applications never hold the upstream credential, and a pattern for onboarding the next application without handing it a secret.

## Detailed description

The business problem is not model quality. It is control. When each application speaks to the model directly, the platform team cannot answer basic questions: which workloads are calling a model, against which endpoint, with which key, and what breaks if that key is revoked this afternoon. Adding a second approved model — a smaller one for triage, a larger one for analysis — multiplies the problem, because every application now carries two credentials and two endpoint URLs.

A gateway moves that responsibility into one deployment. Applications send an ordinary OpenAI-compatible chat request to a single Service, using the same request shape and model name they would use against the model itself. The gateway accepts only approved client networks, forwards `/v1/` traffic to one configured backend cluster, and replaces whatever credential the caller supplied with the upstream credential it holds in a Secret. Rotating a key becomes one Secret update in one namespace instead of a search across every application that ever copied it. Retiring a model becomes an endpoint change in the gateway, not a code change in each consumer. One release fronts one approved endpoint: a second model served elsewhere is a second release with its own Secret, so each credential still lives in exactly one place, but nothing in this chart routes between models. Selecting an upstream per model, routing to an inference pool, and routing by prompt content are separate capabilities; this quickstart configures none of them, and the verification record says so.

The request path is deliberately backend-neutral, so the same contract works whether the approved model is served by Red Hat OpenShift AI on the same cluster or by a hosted endpoint elsewhere. That is also why the default install needs no model at all: leave `model.endpoint` empty and the chart deploys a bundled OpenAI-compatible mock backend, which exercises the identical gateway configuration — routing, credential replacement, network policy — with no GPU, no model quota, and no internet access. You can complete the entire walkthrough in an environment that has never served a model, then point the same release at a real endpoint when one is approved. The same chart has been verified against both kinds of far side: a model served on an Intel accelerator and a model served on CPU only, on the same cluster. The gateway requests no accelerator in either case, because it forwards HTTP and never participates in inference.

### See it in action

The [quickstart video](#watch-the-quickstart) follows a live run of the bundled demo. With `model.endpoint` left empty, the chart deploys a bundled OpenAI-compatible mock backend, so the full request path — routing, credential replacement, network policy, and the learner UI — runs on any cluster with no GPU and no model quota. `make deploy` followed by `make verify-deploy` is the demonstration, and the credential-isolation curl in [Validating the deployment](#validating-the-deployment) is the part worth showing to a reviewer.

The learner UI is the visual tour: it sends a prompt through the gateway exactly as an application would, then displays the status code, latency, model name, and `traceparent` trace ID of that request.

### Architecture diagrams

![Applications call the Praxis AI Gateway Service, which allows approved client networks, routes /v1/ requests, and replaces the caller credential with the upstream key from a Secret before reaching either an approved model endpoint over TLS or the bundled mock backend](docs/images/architecture.png)

The path has five stops. An application sends a chat request to the `ai-gateway-praxis` Service; nothing in that request needs a credential. The gateway's IP allow-list admits only approved client networks. A router sends `/v1/` traffic to a single backend cluster, then a credential-injection filter discards whatever the caller sent and adds the upstream key from a Secret. On the far side of the credential boundary the request either leaves the cluster for an approved endpoint over TLS, with the `Host` header and SNI derived from the endpoint, or lands on the bundled mock backend. The learner UI reaches the gateway the same way an application does, and a default-deny NetworkPolicy closes everything the chart does not explicitly allow.

## Requirements

- An OpenShift cluster you can deploy to, with the `edit` role in a project.
- `oc`, `helm`, `make`, and `python3` on the machine you deploy from.
- AMD64 worker nodes. Praxis AI publishes `linux/amd64` images only.
- No GPU, no model quota, and no storage for the default install.

### Minimum hardware requirements

**Gateway, mock backend, and learner UI (default install):**

| Component | CPU request / limit | Memory request / limit |
|---|---|---|
| Praxis AI Gateway | 100m / 1000m | 128Mi / 512Mi |
| Mock backend (`model.endpoint` empty) | 25m / 250m | 32Mi / 128Mi |
| Learner UI | 100m / 500m | 256Mi / 1Gi |

Total for the default install: 225m CPU requested (1,750m of limits) and 416Mi memory requested (1,664Mi of limits).

**Model (only if you point the gateway at one):**

- CPU, memory, and accelerator requirements are those of the endpoint you approve, not of this quickstart. An external hosted endpoint needs none of the three on your cluster.
- The gateway does not care what serves the model: to it, every backend is an HTTP endpoint that answers on `/v1`. Verified against an Intel accelerator and a CPU-only model server, the two backends available on the cluster used for testing. No other accelerator vendor was available there, so none is claimed.

### Minimum software requirements

| Requirement | Version | Notes |
|---|---|---|
| Red Hat OpenShift | 4.16 or later | Routes, NetworkPolicy, and the `restricted-v2` SCC |
| Helm | 3.14 or later | Installs `chart/` |
| OpenShift CLI (`oc`) | 4.16 or later | Login, project selection, port-forwarding |
| Python | 3.9 or later | Runs the validation client and the offline test suite |
| Praxis AI Gateway | 0.3.0 | Pinned by image digest in `chart/values.yaml` |
| Red Hat OpenShift AI | 2.16 or later | Optional. Needed only if `model.endpoint` points at an OpenShift AI model server |

The default install requires no OpenShift AI operator. The gateway talks to any OpenAI-compatible endpoint you approve.

### Required user permissions

- Create a project, or use an existing project where you hold `edit`.
- Create and modify Deployments, Services, ConfigMaps, Secrets, NetworkPolicies, and Routes in that project. The `edit` role covers all of them.
- No cluster-admin, and no security context constraint changes: every workload in the chart runs as non-root under `restricted-v2` with a read-only root filesystem.

## Deploy

### Prerequisites

1. Log in to the cluster that hosts the deployment:

   ```bash
   oc login --server=https://api.example.com:6443
   ```

2. Confirm the CLI sees the Helm version the chart expects:

   ```bash
   helm version --short
   ```

3. Decide which model the gateway will front:

   | Install mode | `model.endpoint` | What the chart deploys |
   |---|---|---|
   | Default (mock backend) | empty | Gateway, bundled mock backend, learner UI |
   | Approved endpoint | `https://models.example.com` | Gateway, learner UI. No mock, no public gateway Route |

4. If you are using an approved endpoint, confirm from a cluster node that the endpoint answers, and that your cluster may egress to it on the endpoint's port — 443 unless you set `model.port` or put the port in the URL.

> **Private endpoints:** an endpoint whose address is inside `10/8`, `172.16/12`, or `192.168/16` — a model server in another namespace, for example — is blocked by default. Deploy with `ALLOW_PRIVATE_ENDPOINTS=true` to allow it. The mock install sets this for you.

### Installation

1. Deploy the default install — gateway, bundled mock backend, and learner UI:

   ```bash
   make deploy
   ```

   `make deploy` creates or selects the `ai-gateway` project, then runs `helm upgrade --install ai-gateway ./chart --namespace ai-gateway --wait`. Override the project or release name with `PROJECT=` and `RELEASE=`.

2. Or deploy against an approved model endpoint:

   ```bash
   MODEL_ENDPOINT=https://models.example.com \
   MODEL_API_KEY=your-upstream-key \
   MODEL_NAME=approved-model \
   make deploy
   ```

   With `model.endpoint` set, the chart drops the mock backend and does not create a public Route for the gateway: a Route in front of a real credential without a downstream authentication boundary is not safe. Reach the gateway with `oc port-forward` for the validation steps.

3. The release creates the following objects in the project:

   | Object | Name | Purpose |
   |---|---|---|
   | Deployment | `ai-gateway-praxis` | The gateway |
   | Deployment | `ai-gateway-mock` | Bundled mock backend (default install only) |
   | Deployment | `ai-gateway-ui` | Learner UI |
   | Service | `ai-gateway-praxis` | The single endpoint applications call |
   | Secret | `ai-gateway-model-credentials` | Upstream credential, key `api-key` |
   | ConfigMap | `ai-gateway-praxis` | Rendered gateway configuration |
   | NetworkPolicy | `ai-gateway-*` | Default deny, plus required DNS and traffic paths |
   | Route | `ai-gateway-ui`, `ai-gateway-praxis` | Edge TLS (gateway Route: default install only) |

### Validating the deployment

1. Run the included model-access test:

   ```bash
   make verify-deploy
   ```

   The test pod sends a chat completion through the gateway and prints:

   ```text
   SUCCESS: applications reach approved-model through the gateway
   ```

2. Prove credential isolation yourself. Forward the gateway Service and send a request carrying a credential that is deliberately wrong:

   ```bash
   oc port-forward svc/ai-gateway-praxis 8080:8080 &
   curl -sS http://127.0.0.1:8080/v1/chat/completions \
     -H 'Content-Type: application/json' \
     -H 'Authorization: Bearer definitely-not-the-key' \
     -d '{"model":"approved-model","messages":[{"role":"user","content":"hello"}],"max_tokens":10}'
   ```

   The bundled mock backend rejects every key except the one the gateway holds. A `200` response with a `choices` array therefore proves the gateway replaced the caller's header with the upstream credential before the request reached the backend. A request that bypassed the gateway would have failed with `401`.

3. Call the same contract from Python, with no credential configured anywhere:

   ```bash
   export PRAXIS_BASE_URL=http://127.0.0.1:8080
   python3 clients/python/client.py
   ```

4. Open the learner UI, which shows each request's status, latency, and `traceparent` trace ID:

   ```bash
   echo "https://$(oc get route ai-gateway-ui -n ai-gateway -o jsonpath='{.spec.host}')"
   ```

   Submitting the form returns the model name and the mock assistant message.

### Delete

1. Remove the release, which deletes every object it created, including the credential Secret:

   ```bash
   make undeploy
   ```

   This runs `helm uninstall ai-gateway --namespace ai-gateway`.

2. Delete the project if you created it for this quickstart:

   ```bash
   oc delete project ai-gateway
   ```

3. Confirm the environment is back to its previous state:

   ```bash
   oc get project ai-gateway
   ```

   The command should report that the project does not exist. The chart creates no persistent volumes, so no storage cleanup is required.

## Reference

- [Praxis AI Gateway](https://github.com/praxis-proxy/ai) — upstream project, releases, and configuration reference.
- [`chart/values.yaml`](chart/values.yaml) — every setting this quickstart exposes.
- [`docs/verification.md`](docs/verification.md) — what was verified, where, and what remains unverified.
- [`docs/decisions/`](docs/decisions/) — the backend-neutral contract, the Praxis pin, and why this quickstart is its own repository.
- [Helm documentation](https://helm.sh/docs/) — release management and chart structure.
- [OpenShift Routes](https://docs.redhat.com/en/documentation/openshift_container_platform/4.16/html/networking/configuring-routes) — edge termination and route admission.

## Technical details

### Repository structure

```text
.
├── chart/                          # The only deployment path
│   ├── values.yaml                 # model.*, praxis.*, ui.*, route.*
│   ├── files/mock_server.py        # Bundled OpenAI-compatible backend
│   └── templates/
│       ├── _helpers.tpl            # Renders the gateway configuration
│       ├── deployment-*.yaml       # Gateway, mock backend, UI
│       ├── networkpolicy.yaml      # Default deny plus required paths
│       └── tests/                  # Helm test that proves model access
├── tests/                          # Offline suite: chart, config, README
│   └── runtime/amd64-e2e.sh        # Container-level credential replacement proof
├── clients/{python,java,typescript}
├── src/                            # Learner UI source (the chart runs a pinned image)
├── contracts/openapi/              # The application-facing request contract
└── docs/                           # Architecture image, decisions, verification
```

### How the gateway configuration is produced

The chart is the single source of truth for the gateway configuration. `chart/templates/_helpers.tpl` renders the Praxis configuration from `model.*` and `praxis.*` and emits it into the `ai-gateway-praxis` ConfigMap, so there is no second copy of the configuration in the repository to drift. The offline test suite and the runtime test both render the chart and assert on the rendered result; CI validates that rendered configuration against the pinned Praxis image.

The rendered configuration refuses to install an endpoint it cannot represent. Rendering fails if `model.endpoint`:

- does not begin with `http://` or `https://`;
- carries a path other than empty, `/v1`, or `/v1/`;
- embeds credentials, as in `https://user:pass@host`.

`model.port` defaults to 443 for `https` and 80 for `http`. The chart's NetworkPolicy opens egress to that one port and nothing else, so an endpoint on a non-standard port is reachable while every other outbound port stays closed. `model.host_header` defaults to the endpoint hostname and is also used as the TLS SNI value.

The credential is never rendered into the configuration. The chart creates `ai-gateway-model-credentials` with an `api-key` key — preserving an existing key across upgrades, or using the value you supply — and the gateway reads it as `MODEL_API_KEY`. Set `model.existing_secret` to point at a Secret you manage instead.

### Additional clients

The same contract is exercised by a Java and a TypeScript client, both under `clients/`, alongside the Python client used in the main path. From the repository root, on a machine that can reach the gateway:

```bash
# TypeScript, via tsx 4.20.5
(cd clients/typescript && npm install \
  && PRAXIS_BASE_URL=http://127.0.0.1:8080 npm run invoke)

# Java 17 or later
(cd clients/java && javac -d /tmp/out src/main/java/com/redhat/praxis/PraxisClient.java \
  && PRAXIS_BASE_URL=http://127.0.0.1:8080 java -cp /tmp/out com.redhat.praxis.PraxisClient)
```

Neither client sends an `Authorization` header. That is the point: they cannot, because they have no credential to send.

## Tags

- **Title:** Govern AI model access with an AI gateway on OpenShift
- **Description:** Give every application one controlled path to approved models. Deploy Praxis AI Gateway on OpenShift and prove credential isolation from three languages.
- **Industry:** Media and IT services
- **Product:** Red Hat OpenShift AI
- **Use case:** Security, compliance
- **Partner:** N/A
