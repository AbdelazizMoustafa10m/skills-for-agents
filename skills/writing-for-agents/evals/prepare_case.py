"""Materialize one behavioral case without exposing evaluator criteria or calling a model."""

import argparse
import json
from pathlib import Path, PurePosixPath, PureWindowsPath


def prepare(cases_file: Path, case_id: str, output: Path) -> Path:
    cases = json.loads(cases_file.read_text(encoding="utf-8"))["cases"]
    matches = [case for case in cases if case["id"] == case_id]
    if len(matches) != 1:
        raise ValueError(f"Expected one case {case_id!r}, found {len(matches)}")
    case = matches[0]
    output = output.resolve()
    planned = []
    seen: set[str] = set()
    for name, content in case["files"].items():
        posix, windows = PurePosixPath(name), PureWindowsPath(name)
        if (
            not name
            or posix.is_absolute()
            or windows.drive
            or "\\" in name
            or ".." in posix.parts
            or ":" in name
        ):
            raise ValueError(f"Invalid fixture path: {name!r}")
        target = (output / name).resolve()
        if not target.is_relative_to(output) or target == output:
            raise ValueError(f"Fixture escapes output: {name!r}")
        # Compare normalized paths so "./task.txt" or a second "./facts.txt" can't overwrite silently.
        key = str(target).casefold()
        if key == str(output / "task.txt").casefold() or key in seen:
            raise ValueError(f"Reserved or duplicate fixture path: {name!r}")
        seen.add(key)
        if not isinstance(content, str):
            raise ValueError(f"Fixture content must be text: {name!r}")
        planned.append((target, content))
    # Fresh output keeps baseline and revision runs from contaminating each other.
    output.mkdir(parents=True, exist_ok=False)
    for target, content in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    task = output / "task.txt"
    task.write_text(case["prompt"] + "\n", encoding="utf-8")
    return task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases_file", type=Path)
    parser.add_argument("case_id")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(prepare(args.cases_file, args.case_id, args.output))
