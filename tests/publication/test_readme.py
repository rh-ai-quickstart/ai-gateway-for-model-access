import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
LINES = README.splitlines()

ACTION_VERBS = {
    "Deploy", "Govern", "Boost", "Accelerate", "Protect", "Secure", "Build",
    "Simplify", "Automate", "Modernize", "Reduce", "Improve", "Scale",
}

INDUSTRIES = {
    "Automotive", "Banking and securities", "Broadcasting and cable", "Education",
    "Government", "Health insurance payer", "Healthcare provider", "Insurance",
    "Life sciences", "Manufacturing", "Media and IT services", "Retail",
    "Telecommunications", "Transportation", "Utilities", "Wholesale trade",
}


def h1():
    return next(line for line in LINES if line.startswith("# "))


def short_description():
    start = LINES.index(h1()) + 1
    for line in LINES[start:]:
        stripped = line.strip()
        if stripped.startswith("## "):
            break
        if stripped and not stripped.startswith((">", "<!--")):
            return stripped
    raise AssertionError("README has no short description under the title")


def h2_sections():
    return [line[3:].strip() for line in LINES if line.startswith("## ")]


def h3_sections():
    return [line[4:].strip() for line in LINES if line.startswith("### ")]


def tags():
    start = LINES.index("## Tags")
    block = {}
    for line in LINES[start:]:
        match = re.match(r"- \*\*(.+?):\*\*\s*(.+)", line.strip())
        if match:
            block[match.group(1)] = match.group(2).strip()
    return block


def test_title_is_action_focused_and_short():
    title = h1().removeprefix("# ").strip()

    assert len(title) <= 64, f"title is {len(title)} characters"
    assert title.split()[0] in ACTION_VERBS, f"{title.split()[0]!r} is not an action verb"


def test_short_description_fits_the_catalog_limit():
    description = short_description()

    assert len(description) <= 160, f"description is {len(description)} characters"


def test_sections_follow_the_catalog_order():
    expected = ["Table of Contents", "Overview", "Detailed description", "Requirements", "Deploy", "Reference", "Tags"]
    sections = h2_sections()

    positions = []
    for name in expected:
        assert name in sections, f"missing section: {name}"
        positions.append(sections.index(name))

    assert positions == sorted(positions), f"sections out of order: {sections}"


def test_deploy_section_has_the_required_subsections():
    subsections = h3_sections()

    for name in [
        "See it in action",
        "Architecture diagrams",
        "Minimum hardware requirements",
        "Minimum software requirements",
        "Required user permissions",
        "Prerequisites",
        "Installation",
        "Validating the deployment",
        "Delete",
    ]:
        assert name in subsections, f"missing subsection: {name}"


def test_every_table_of_contents_link_resolves():
    contents = README.split("## Table of Contents")[1].split("## Overview")[0]
    anchors = {
        re.sub(r"[^a-z0-9 -]", "", line[3:].strip().lower()).replace(" ", "-")
        for line in LINES
        if line.startswith(("## ", "### "))
    }

    for target in re.findall(r"\]\(#([^)]+)\)", contents):
        assert target in anchors, f"broken anchor: #{target}"


def test_deploy_uses_make_targets_not_raw_cluster_commands():
    deploy = README.split("### Installation")[1].split("### Validating the deployment")[0]

    assert "make deploy" in deploy
    assert "oc apply" not in deploy
    assert "kubectl apply" not in deploy
    assert "helm install" not in deploy.split("make deploy")[0]


def test_tags_block_is_complete_and_consistent():
    block = tags()

    for field in ["Title", "Description", "Industry", "Product", "Use case", "Partner"]:
        assert field in block, f"missing tag: {field}"

    assert block["Title"] == h1().removeprefix("# ").strip()
    assert block["Description"] == short_description()
    assert len(block["Title"]) <= 64
    assert len(block["Description"]) <= 160
    assert block["Industry"] in INDUSTRIES, f"{block['Industry']!r} is not a catalog industry"
