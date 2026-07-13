"""List STEP assembly occurrence labels used by the CAD-to-URDF pipeline."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


OCCURRENCE_RE = re.compile(
    r"#(?P<id>\d+)\s*=\s*NEXT_ASSEMBLY_USAGE_OCCURRENCE\s*"
    r"\((?P<body>.*?)\)\s*;",
    re.DOTALL,
)
QUOTED_RE = re.compile(r"'((?:[^']|'')*)'")


def _step_string(value: str) -> str:
    return value.replace("''", "'")


def read_occurrences(step_path: Path) -> list[dict[str, str]]:
    text = step_path.read_text(encoding="utf-8", errors="replace")
    occurrences: list[dict[str, str]] = []

    for match in OCCURRENCE_RE.finditer(text):
        quoted = [_step_string(item) for item in QUOTED_RE.findall(match.group("body"))]
        if not quoted:
            continue
        label = quoted[0]
        occurrences.append(
            {
                "record_id": f"#{match.group('id')}",
                "label": label,
                "urdf_link_candidate": label.removesuffix(":1"),
            }
        )

    return occurrences


def print_markdown(occurrences: list[dict[str, str]]) -> None:
    print("| STEP record | STEP label | URDF link candidate |")
    print("|---|---|---|")
    for occurrence in occurrences:
        print(
            "| {record_id} | `{label}` | `{urdf_link_candidate}` |".format(
                **occurrence
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract STEP assembly occurrence labels for URDF link mapping."
    )
    parser.add_argument("step_path", type=Path, help="Path to the STEP assembly.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON instead of a Markdown table.",
    )
    args = parser.parse_args()

    occurrences = read_occurrences(args.step_path)
    if args.json:
        print(json.dumps(occurrences, indent=2))
    else:
        print_markdown(occurrences)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
