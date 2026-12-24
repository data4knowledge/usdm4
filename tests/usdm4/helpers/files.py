import json
from pathlib import Path

REPOSITORY = Path(__file__).parents[3]
PACKAGE_ROOT = str(REPOSITORY / "src" / "usdm4")


def file_path(sub_dir: str, filename: str) -> str:
    return str(REPOSITORY / "tests" / "usdm4" / "test_files" / sub_dir / filename)


def write_json_file(sub_dir: str, filename: str, result: str):
    with open(file_path(sub_dir, filename), "w", encoding="utf-8") as f:
        f.write(json.dumps(json.loads(result), indent=2))


def read_json_file(sub_dir: str, filename: str):
    with open(file_path(sub_dir, filename), "r") as f:
        return json.dumps(
            json.load(f)
        )  # Odd, but doing it for consistency of processing
