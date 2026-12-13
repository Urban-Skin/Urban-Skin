"""Generate the public gallery from three licensed local corrosion examples."""

import argparse
import asyncio
import base64
import io
import json
from pathlib import Path

from fastapi import UploadFile
from PIL import Image
from starlette.datastructures import Headers

from backend.app.inference import InferenceService, overlay_color
from urban_skin.decision.labels import friendly_label

SOURCE = (
    Path("data/Corrosion Condition State Semantic Segmentation Dataset")
    / "Corrosion Condition State Classification"
    / "Corrosion Condition State Classification/original/Test/images"
)
ATTRIBUTION = "Eric Bianchi and Matthew Hebdon, Virginia Tech (CC0)"
EXAMPLES = (
    ("10.jpeg", "Broad surface staining", "Highlighted areas cover much of the metal surface."),
    ("0.jpeg", "Uneven staining", "The overlay shows how markings follow the visible surface."),
    ("11.jpeg", "A small patch", "A few highlighted regions are visible in this example."),
)


def save_preview(data: bytes, target: Path) -> None:
    with Image.open(io.BytesIO(data)) as image:
        preview = image.convert("RGB")
        preview.thumbnail((640, 640), Image.Resampling.LANCZOS)
        preview.save(target, format="JPEG", quality=83, optimize=True)


async def generate(source: Path, output: Path, checkpoint: Path) -> None:
    service = InferenceService()
    service.model_paths["corrosion"] = checkpoint
    output.mkdir(parents=True, exist_ok=True)
    samples = []
    for index, (filename, label, description) in enumerate(EXAMPLES, start=1):
        contents = (source / filename).read_bytes()
        upload = UploadFile(io.BytesIO(contents), filename=filename, headers=Headers({
            "content-type": "image/jpeg",
        }))
        result = await service.predict(upload, "corrosion", include_overlay=True)
        await upload.close()
        if not result.overlay_data_url:
            raise RuntimeError(f"No overlay returned for {filename}.")
        identifier = f"steel-{index}"
        original_name = f"{identifier}-original.jpg"
        overlay_name = f"{identifier}-overlay.jpg"
        save_preview(contents, output / original_name)
        overlay = base64.b64decode(result.overlay_data_url.split(",", 1)[1])
        save_preview(overlay, output / overlay_name)
        legend = []
        for class_id, (name, percent) in enumerate(result.class_percentages.items(), start=1):
            if percent > 0:
                color = "#{:02x}{:02x}{:02x}".format(*overlay_color(class_id))
                legend.append({"label": friendly_label(name), "color": color})
        samples.append({
            "id": identifier,
            "label": label,
            "description": description,
            "original": f"/samples/{original_name}",
            "overlay": f"/samples/{overlay_name}",
            "attribution": ATTRIBUTION,
            "legend": legend,
        })
    manifest = json.dumps({"samples": samples}, ensure_ascii=False, indent=2) + "\n"
    (output / "manifest.json").write_text(manifest, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=Path("frontend/public/samples"))
    parser.add_argument(
        "--checkpoint", type=Path, default=Path("models/corrosion_tiny_unet_weighted.pt")
    )
    args = parser.parse_args()
    asyncio.run(generate(args.source, args.output, args.checkpoint))
    print(f"Wrote {len(EXAMPLES)} image pairs and their manifest to {args.output}")


if __name__ == "__main__":
    main()
