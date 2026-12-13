"""Record an exported model in a separate local MLflow Registry."""

import argparse
import hashlib
from pathlib import Path

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException


def register(path: Path, registry: Path, name: str, alias: str | None, validation_run: str | None):
    if path.suffix.lower() != ".onnx" or not path.is_file():
        raise ValueError("Export the existing checkpoint to an .onnx file first.")
    registry.parent.mkdir(parents=True, exist_ok=True)
    store_uri = f"sqlite:///{registry.resolve().as_posix()}"
    client = MlflowClient(tracking_uri=store_uri, registry_uri=store_uri)
    try:
        client.create_registered_model(name)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_ALREADY_EXISTS":
            raise

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    source = path.resolve().as_uri()
    versions = client.search_model_versions(f"name='{name}'")
    version = next(
        (item for item in versions if item.tags.get("sha256") == digest and item.source == source),
        None,
    )
    if version is None:
        tags = {"sha256": digest, "runtime": "ONNX Runtime"}
        if validation_run:
            tags["local_validation_run"] = validation_run
        version = client.create_model_version(name, source=source, tags=tags)
    if alias:
        client.set_registered_model_alias(name, alias, version.version)
    return version.version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument(
        "--registry-db", type=Path, default=Path("artifacts/urban_skin_registry.db")
    )
    parser.add_argument("--name", default="urban-skin-corrosion")
    parser.add_argument("--alias", choices=("candidate", "champion"))
    parser.add_argument("--validation-run")
    args = parser.parse_args()
    if not args.name or not all(ch.isalnum() or ch in "-_." for ch in args.name):
        parser.error("Use only letters, numbers, dashes, dots or underscores in a model name.")
    version = register(args.model, args.registry_db, args.name, args.alias, args.validation_run)
    alias = f" with alias {args.alias}" if args.alias else ""
    print(f"Registered {args.name} version {version}{alias} in {args.registry_db}")


if __name__ == "__main__":
    main()
