import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]


def test_repository_has_the_required_artifacts():
    for path in [
        "README.md",
        "LICENSE",
        "chart/Chart.yaml",
        "chart/values.yaml",
        "chart/files/mock_server.py",
        ".github/workflows/ci.yaml",
        "docs/verification.md",
    ]:
        assert (ROOT / path).is_file(), f"missing {path}"


def test_architecture_image_lands_where_the_catalog_expects_it():
    images = [path for path in (ROOT / "docs/images").glob("*") if path.suffix in {".png", ".svg", ".jpg"}]

    assert images, "docs/images has no diagram"


def test_license_is_apache_two():
    license_text = (ROOT / "LICENSE").read_text()

    assert "Apache License" in license_text
    assert "Version 2.0" in license_text


def test_makefile_exposes_the_documented_targets():
    makefile = (ROOT / "Makefile").read_text()
    targets = set(re.findall(r"^([a-zA-Z_-]+):", makefile, re.MULTILINE))

    assert {"project", "deploy", "verify-deploy", "undeploy", "test"} <= targets


def test_chart_pins_its_images():
    values = yaml.safe_load((ROOT / "chart/values.yaml").read_text())

    assert values["praxis"]["image"].startswith("ghcr.io/praxis-proxy/ai@sha256:")
    assert "@sha256:" in values["ui"]["image"]
    assert values["mock_backend"]["image"].startswith("registry.access.redhat.com/ubi9/python-312")


def test_chart_ships_a_model_access_test():
    test_pod = (ROOT / "chart/templates/tests/test-model-access.yaml").read_text()

    assert "helm.sh/hook: test" in test_pod
    assert "/v1/chat/completions" in test_pod


def test_lab_only_material_stays_out_of_the_quickstart():
    for path in [
        "DESIGN.md",
        "features",
        "deploy",
        "config",
        "backend",
        "runtime-automation",
        "docs/decisions/0002-red-hat-primary-platform.md",
        "docs/decisions/0003-progressive-tracks.md",
        "docs/decisions/0005-publication-shape.md",
        "docs/decisions/0006-authenticated-learner-ui.md",
        "tests/validation_matrix.yaml",
        "tests/competency_rubric.yaml",
        "tests/claim_registry.yaml",
        "tests/benchmark_rubric.yaml",
    ]:
        assert not (ROOT / path).exists(), f"{path} belongs to the lab, not the quickstart"


def test_readme_links_resolve():
    readme = ROOT / "README.md"
    text = readme.read_text()
    missing = []

    for target in re.findall(r"\]\(([^)#][^)]*)\)", text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if not (readme.parent / target).exists():
            missing.append(target)

    assert not missing, f"broken links: {missing}"
