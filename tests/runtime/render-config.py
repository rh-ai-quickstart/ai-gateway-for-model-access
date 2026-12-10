"""Write the chart's rendered Praxis configuration to a file for runtime validation.

Usage: render-config.py <helm-template-output.yaml> <config-output.yaml>
"""

import sys

import yaml


def main() -> None:
    with open(sys.argv[1]) as stream:
        documents = [item for item in yaml.safe_load_all(stream) if item]
    configmap = next(item for item in documents if item["kind"] == "ConfigMap")
    with open(sys.argv[2], "w") as stream:
        stream.write(configmap["data"]["praxis-ai.yaml"])


if __name__ == "__main__":
    main()
