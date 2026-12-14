"""Verify the local MLflow model registry, exported artifacts, and run lineage."""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(registry: Path, tracking: Path, served_model: Path) -> bool:
    uri = f"{registry.resolve().as_uri()}?mode=ro"
    served_digest = sha256(served_model)
    healthy = True
    champion_matches = False
    with sqlite3.connect(uri, uri=True) as db:
        versions = db.execute(
            "SELECT name, version, status, source FROM model_versions ORDER BY name, version"
        ).fetchall()
        aliases = db.execute(
            "SELECT name, alias, version FROM registered_model_aliases ORDER BY name, alias"
        ).fetchall()
        for name, version, status, source in versions:
            tags = dict(db.execute(
                "SELECT key, value FROM model_version_tags WHERE name=? AND version=?",
                (name, version),
            ))
            location = urlsplit(source)
            if location.scheme != "file" or location.netloc not in {"", "localhost"}:
                print(f"{name} v{version}: expected a local artifact URI")
                healthy = False
                continue
            artifact = Path(url2pathname(location.path))
            artifact_digest = sha256(artifact) if artifact.is_file() else None
            run = tags.get("local_validation_run", "")
            run_exists = len(run) == 32 and run.isalnum() and any(
                tracking.glob(f"*/{run}/meta.yaml")
            )
            matches = (
                status == "READY" and artifact_digest is not None
                and artifact_digest == tags.get("sha256") and run_exists
            )
            print(f"{name} v{version}: {'OK' if matches else 'CHECK'} ({artifact.name}, {run})")
            healthy &= matches
            if name == "urban-skin-corrosion" and (name, "champion", version) in aliases:
                champion_matches = artifact_digest == served_digest
                print(f"  Corrosion serving file matches champion: {champion_matches}")
        for name, alias, version in aliases:
            print(f"{name} @{alias} -> v{version}")
        return healthy and champion_matches


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("artifacts/urban_skin_registry.db"))
    parser.add_argument("--tracking", type=Path, default=Path("mlruns"))
    parser.add_argument(
        "--served-model", type=Path, default=Path("models/corrosion_tiny_unet_weighted.onnx")
    )
    args = parser.parse_args()
    if not check(args.registry, args.tracking, args.served_model):
        raise SystemExit("One or more registry checks failed.")


if __name__ == "__main__":
    main()
