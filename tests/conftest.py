import functools
import pathlib
import shutil
import subprocess

import pytest
import yaml


ROOT = pathlib.Path(__file__).resolve().parents[1]
CHART = ROOT / "chart"


def helm_template(*extra_args: str):
    """Render the chart the way a user installs it, and return the objects."""
    result = render_raw(*extra_args)
    assert result.returncode == 0, result.stderr
    return [document for document in yaml.safe_load_all(result.stdout) if document]


def render_raw(*extra_args: str):
    """Render the chart and return the completed process, failures included."""
    helm = shutil.which("helm")
    if not helm:
        pytest.skip("helm is required to validate the chart")

    return subprocess.run(
        [helm, "template", "quickstart", str(CHART), *extra_args],
        capture_output=True,
        text=True,
    )


@functools.lru_cache(maxsize=None)
def _render(*extra_args: str):
    return helm_template(*extra_args)


def by_kind(documents, kind, name=None):
    selected = [item for item in documents if item.get("kind") == kind]
    if name is not None:
        selected = [item for item in selected if item["metadata"]["name"] == name]
    return selected


def one(documents, kind, name=None):
    matches = by_kind(documents, kind, name)
    assert len(matches) == 1, f"expected one {kind} {name or ''}, found {len(matches)}"
    return matches[0]


@pytest.fixture(scope="session")
def manifest():
    """The default install: bundled mock backend, no external model."""
    return _render()


@pytest.fixture(scope="session")
def manifest_with_model():
    """The install a customer uses for a real endpoint."""
    return _render(
        "--set", "model.endpoint=https://models.example.com",
        "--set", "model.api_key=example-key",
    )


@pytest.fixture(scope="session")
def manifest_ui_off():
    return _render("--set", "ui.enabled=false")


@pytest.fixture(scope="session")
def praxis_config(manifest):
    configmap = one(manifest, "ConfigMap", "quickstart-praxis")
    return yaml.safe_load(configmap["data"]["praxis-ai.yaml"])


@pytest.fixture(scope="session")
def praxis_config_with_model(manifest_with_model):
    configmap = one(manifest_with_model, "ConfigMap", "quickstart-praxis")
    return yaml.safe_load(configmap["data"]["praxis-ai.yaml"])


def filters(config):
    return {
        item["filter"]: item
        for chain in config["filter_chains"]
        for item in chain["filters"]
    }
