import json
from pathlib import Path

REPOSITORY = Path(__file__).parents[3]
PACKAGE_ROOT = str(REPOSITORY / "src" / "usdm4")

# Real files, exported by several versions of two systems, each with its faults: the
# number in the file name -> where the file is.
SAMPLES = {
    path.stem.removeprefix("sample_usdm_"): str(path)
    for path in sorted((REPOSITORY / "validate" / "samples").glob("*.json"))
}


def file_path(sub_dir: str, filename: str) -> str:
    return str(REPOSITORY / "tests" / "usdm4" / "test_files" / sub_dir / filename)


def write_json_file(sub_dir: str, filename: str, result: str):
    with open(file_path(sub_dir, filename), "w", encoding="utf-8") as f:
        f.write(json.dumps(json.loads(result), indent=2))


def read_json_file(sub_dir: str, filename: str):
    with open(file_path(sub_dir, filename), "r", encoding="utf-8") as f:
        return json.dumps(
            json.load(f)
        )  # Odd, but doing it for consistency of processing
