from conftest import by_kind, helm_template, one


def test_default_install_creates_the_expected_objects(manifest):
    kinds = [item["kind"] for item in manifest]

    assert kinds.count("Deployment") == 3  # gateway, mock backend, UI
    assert kinds.count("Service") == 3
    assert kinds.count("ConfigMap") == 2
    assert kinds.count("NetworkPolicy") == 5
    assert kinds.count("Route") == 2
    assert kinds.count("Secret") == 1


def test_gateway_runs_restricted_and_non_root(manifest):
    pod_spec = one(manifest, "Deployment", "quickstart-praxis")["spec"]["template"]["spec"]
    container = pod_spec["containers"][0]
    security_context = container["securityContext"]

    assert container["image"].startswith("ghcr.io/praxis-proxy/ai@sha256:")
    assert pod_spec["securityContext"]["runAsNonRoot"] is True
    assert security_context["allowPrivilegeEscalation"] is False
    assert security_context["readOnlyRootFilesystem"] is True
    assert security_context["capabilities"]["drop"] == ["ALL"]


def test_gateway_probes_the_loopback_admin_listener(manifest):
    container = one(manifest, "Deployment", "quickstart-praxis")["spec"]["template"]["spec"]["containers"][0]

    for probe in ("readinessProbe", "livenessProbe"):
        command = " ".join(container[probe]["exec"]["command"])
        assert "127.0.0.1:9901/healthy" in command


def test_admin_listener_is_not_published_by_the_service(manifest):
    service = one(manifest, "Service", "quickstart-praxis")

    assert [port["port"] for port in service["spec"]["ports"]] == [8080]


def test_secret_is_referenced_rather_than_inlined(manifest):
    container = one(manifest, "Deployment", "quickstart-praxis")["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item for item in container["env"]}

    reference = env["MODEL_API_KEY"]["valueFrom"]["secretKeyRef"]
    assert reference["name"] == "quickstart-model-credentials"
    assert reference["key"] == "api-key"
    assert "value" not in env["MODEL_API_KEY"]


def test_network_policy_allows_openshift_dns_on_5353(manifest):
    # OVN-Kubernetes evaluates DNS after service DNAT, so the dns-default pods
    # are reached on 5353 and port 53 alone is not enough.
    policy = one(manifest, "NetworkPolicy", "quickstart-gateway-traffic")
    egress = str(policy["spec"]["egress"])

    assert "openshift-dns" in egress
    assert "5353" in egress


def test_ui_calls_only_the_gateway(manifest):
    container = one(manifest, "Deployment", "quickstart-ui")["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item["value"] for item in container["env"]}

    assert env == {"PRAXIS_BASE_URL": "http://quickstart-praxis:8080", "PRAXIS_MODEL": "approved-model"}


def test_ui_can_be_disabled(manifest_ui_off):
    assert not by_kind(manifest_ui_off, "Deployment", "quickstart-ui")
    assert not by_kind(manifest_ui_off, "Route", "quickstart-ui")
    assert one(manifest_ui_off, "Deployment", "quickstart-praxis")


def test_real_endpoint_install_drops_the_mock_and_the_public_route(manifest_with_model):
    names = [item["metadata"]["name"] for item in manifest_with_model]

    assert not by_kind(manifest_with_model, "Deployment", "quickstart-mock")
    assert not by_kind(manifest_with_model, "Service", "quickstart-mock")
    assert not by_kind(manifest_with_model, "Route", "quickstart-praxis")
    assert "quickstart-ui" in names


def _gateway_egress(*values: str):
    documents = helm_template(*values)
    policy = next(
        item
        for item in documents
        if item["kind"] == "NetworkPolicy"
        and item["metadata"]["name"].endswith("-gateway-traffic")
    )
    return policy["spec"]["egress"]


def _upstream_ports(egress):
    return [
        rule["ports"][0]["port"]
        for rule in egress
        if any(port["port"] not in (53, 5353) for port in rule["ports"])
    ]


def test_egress_opens_the_configured_upstream_port():
    # A real endpoint may sit on any port, so the policy has to track
    # model.port rather than assuming 443 and 80.
    assert _upstream_ports(_gateway_egress(
        "--set", "model.endpoint=https://models.example.com:8443/v1"
    )) == [8443]


def test_egress_derives_the_port_from_the_endpoint_when_unset():
    assert _upstream_ports(_gateway_egress(
        "--set", "model.endpoint=http://gw-predictor.ns.svc.cluster.local:8080"
    )) == [8080]


def test_egress_falls_back_to_the_scheme_default_port():
    assert _upstream_ports(_gateway_egress(
        "--set", "model.endpoint=https://models.example.com"
    )) == [443]


def test_egress_honours_the_model_port_override():
    assert _upstream_ports(_gateway_egress(
        "--set", "model.endpoint=https://models.example.com",
        "--set", "model.port=9443",
    )) == [9443]


def test_mock_install_keeps_egress_closed_to_the_mock_backend(manifest):
    egress = _gateway_egress()
    upstream = [
        rule for rule in egress if any(
            port["port"] not in (53, 5353) for port in rule["ports"]
        )
    ]

    assert len(upstream) == 1
    assert upstream[0]["to"][0]["podSelector"]["matchLabels"][
        "app.kubernetes.io/component"
    ] == "mock-backend"


def test_the_helm_test_pod_is_governed_and_can_reach_the_gateway(manifest):
    # The test pod carries part-of, so default-deny applies to it. Without an
    # explicit policy it loses DNS and the Helm test fails with curl exit 6.
    pod = one(manifest, "Pod", "quickstart-test-model-access")
    policy = next(
        item
        for item in manifest
        if item["kind"] == "NetworkPolicy"
        and item["metadata"]["name"].endswith("-test-traffic")
    )

    assert pod["metadata"]["labels"]["app.kubernetes.io/component"] == "test"
    assert policy["spec"]["podSelector"]["matchLabels"] == {
        "app.kubernetes.io/name": "ai-gateway-for-model-access",
        "app.kubernetes.io/component": "test",
    }
    ports = {
        port["port"] for rule in policy["spec"]["egress"] for port in rule["ports"]
    }
    assert 8080 in ports
    assert {53, 5353} <= ports
