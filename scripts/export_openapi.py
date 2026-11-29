"""Генерирует детерминированный OpenAPI-контракт из FastAPI-приложения.

FastAPI не знает о кастомном формате ошибок и не описывает тело успешного
ответа, поэтому схема дополняется наложением contracts/openapi-overlay.json.
"""

import json
from pathlib import Path
from typing import Any

from le_codes_hackathon.main import app

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "contracts" / "openapi.json"
OVERLAY_PATH = ROOT / "contracts" / "openapi-overlay.json"


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_overlay(schema: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    for dotted_path, keys in overlay.get("remove", {}).items():
        target: Any = schema
        for part in dotted_path.split("."):
            target = target[part]
        for key in keys:
            target.pop(key, None)
    return _deep_merge(schema, overlay.get("merge", {}))


def main() -> None:
    overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
    schema = _apply_overlay(app.openapi(), overlay)
    OUTPUT_PATH.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"OpenAPI schema written to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
