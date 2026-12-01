#!/usr/bin/env python3
"""Render build/sirocco-bom.csv as a Markdown table in README.md."""

import csv
import json
import re
from pathlib import Path

bom = Path("build/sirocco-bom.csv")
readme = Path("README.md")
if not bom.is_file():
    raise SystemExit("Run `make bom` before rendering the README BOM.")

with bom.open(newline="", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))
with Path("scripts/bom_names.json").open(encoding="utf-8") as file:
    names = json.load(file)
if missing := {row["LCSC Part #"] for row in rows} - names.keys():
    raise SystemExit(f"Missing BOM names for: {', '.join(sorted(missing))}")

headers = ["Part", "Use", "Quantity", "Link"]
data = [
    [
        row["Comment"].replace("|", r"\|"),
        names[row["LCSC Part #"]],
        row["Quantity"],
        f"[{row['LCSC Part #']}](https://www.lcsc.com/search?q={row['LCSC Part #']})",
    ]
    for row in rows
]
widths = [max(len(column) for column in columns) for columns in zip(headers, *data)]


def markdown_row(cells):
    return (
        "| "
        + " | ".join(
            cell.rjust(width) if index == 2 else cell.ljust(width)
            for index, (cell, width) in enumerate(zip(cells, widths))
        )
        + " |"
    )


table = "\n".join(
    [
        "## BOM",
        "",
        markdown_row(headers),
        "| "
        + " | ".join(
            "-" * (width - 1) + ":" if index == 2 else "-" * width
            for index, width in enumerate(widths)
        )
        + " |",
        *(markdown_row(row) for row in data),
    ]
)
original = readme.read_text(encoding="utf-8")
text = original
match = re.search(r"(?ms)^## BOM\n.*?(?=^## |\Z)", text)
if match:
    following = text[match.end() :]
    text = text[: match.start()] + table + ("\n\n" + following if following else "\n")
else:
    text = text.rstrip() + "\n\n" + table + "\n"
if text != original:
    readme.write_text(text, encoding="utf-8")
