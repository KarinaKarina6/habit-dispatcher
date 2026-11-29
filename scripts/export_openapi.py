"""Генерирует детерминированный OpenAPI-контракт из FastAPI-приложения."""

import json
from pathlib import Path

from le_codes_hackathon.main import app

OUTPUT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"OpenAPI schema written to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
