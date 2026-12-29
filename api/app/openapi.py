"""Print the OpenAPI document as YAML: ``python -m app.openapi > ../docs/openapi.yaml``.

The integration suite fails if the committed file and the running app disagree."""

import sys

import yaml

from app.config import Settings
from app.main import create_app


def main() -> None:
    app = create_app(Settings())
    yaml.safe_dump(app.openapi(), sys.stdout, sort_keys=False, allow_unicode=True, width=100)


if __name__ == "__main__":
    main()
