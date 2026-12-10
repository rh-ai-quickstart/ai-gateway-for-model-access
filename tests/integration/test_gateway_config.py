import yaml

from conftest import ROOT, filters, helm_template, one, render_raw


def test_gateway_routes_v1_requests_to_the_bundled_mock(praxis_config):
    route = filters(praxis_config)["router"]["routes"][0]
    cluster = filters(praxis_config)["load_balancer"]["clusters"][0]

    assert route == {"path_prefix": "/v1/", "cluster": "model-backend"}
    assert cluster["endpoints"] == ["quickstart-mock:8000"]
    assert "tls" not in cluster


def test_admin_listener_stays_on_loopback(praxis_config):
    # A full config file replaces the built-in default, so the loopback admin
    # listener has to be present or the container probes never pass.
    assert praxis_config["admin"]["address"] == "127.0.0.1:9901"
    assert praxis_config["listeners"][0]["address"] == "0.0.0.0:8080"


def test_gateway_owns_the_upstream_credential(praxis_config):
    credential = filters(praxis_config)["credential_injection"]["clusters"][0]

    assert credential["env_var"] == "MODEL_API_KEY"
    assert credential["strip_client_credential"] is True
    assert credential["header"] == "Authorization"
    assert "gateway-owned" not in str(praxis_config)


def test_private_endpoints_are_allowed_only_for_the_mock(praxis_config):
    assert praxis_config["insecure_options"]["allow_private_endpoints"] is True


def test_real_endpoint_replaces_the_mock_without_changing_the_contract(praxis_config_with_model):
    routed = filters(praxis_config_with_model)

    assert "headers" in routed
    assert routed["headers"]["request_set"] == [{"name": "Host", "value": "models.example.com"}]

    cluster = routed["load_balancer"]["clusters"][0]
    assert cluster["endpoints"] == ["models.example.com:443"]
    assert cluster["tls"] == {"sni": "models.example.com"}
    assert routed["credential_injection"]["clusters"][0]["env_var"] == "MODEL_API_KEY"

    # The application-facing contract is unchanged: same route, same cluster name.
    assert routed["router"]["routes"][0] == {"path_prefix": "/v1/", "cluster": "model-backend"}


def test_private_endpoint_opt_in_is_required_for_a_real_backend(praxis_config_with_model):
    assert "insecure_options" not in praxis_config_with_model


def test_endpoint_must_be_an_http_url():
    result = render_raw("--set", "model.endpoint=ftp://models.example.com")

    assert result.returncode != 0
    assert "must start with http" in result.stderr


def test_endpoint_rejects_embedded_credentials():
    result = render_raw("--set", "model.endpoint=https://user:pass@models.example.com")

    assert result.returncode != 0
    assert "must not contain credentials" in result.stderr


def test_endpoint_rejects_a_path_that_is_not_v1():
    result = render_raw("--set", "model.endpoint=https://models.example.com/chat")

    assert result.returncode != 0
    assert "path must be empty or /v1" in result.stderr


def test_model_name_is_forwarded_unchanged():
    values = yaml.safe_load((ROOT / "chart/values.yaml").read_text())

    assert values["model"]["name"] == "approved-model"
    for key in ("endpoint", "api_key", "existing_secret", "port", "host_header"):
        assert key in values["model"]


def _backend_cluster(*values: str):
    config = one(
        helm_template("--show-only", "templates/configmap-praxis.yaml", *values),
        "ConfigMap",
    )
    return filters(yaml.safe_load(config["data"]["praxis-ai.yaml"]))["load_balancer"][
        "clusters"
    ][0]


def test_endpoint_port_is_taken_from_the_url_when_given():
    cluster = _backend_cluster("--set", "model.endpoint=http://127.0.0.1:8000")

    assert cluster["endpoints"] == ["127.0.0.1:8000"]
    assert "tls" not in cluster


def test_endpoint_port_defaults_to_https_when_omitted():
    cluster = _backend_cluster("--set", "model.endpoint=https://models.example.com")

    assert cluster["endpoints"] == ["models.example.com:443"]
    assert cluster["tls"]["sni"] == "models.example.com"


def test_endpoint_port_defaults_to_http_when_omitted():
    cluster = _backend_cluster("--set", "model.endpoint=http://models.example.com")

    assert cluster["endpoints"] == ["models.example.com:80"]
    assert "tls" not in cluster


def test_endpoint_port_survives_a_v1_path():
    cluster = _backend_cluster(
        "--set", "model.endpoint=https://models.example.com:8443/v1"
    )

    assert cluster["endpoints"] == ["models.example.com:8443"]


def test_model_port_overrides_the_endpoint_port():
    cluster = _backend_cluster(
        "--set", "model.endpoint=https://models.example.com",
        "--set", "model.port=9443",
    )

    assert cluster["endpoints"] == ["models.example.com:9443"]
