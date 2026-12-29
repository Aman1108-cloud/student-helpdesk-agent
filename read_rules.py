"""Read the rule documents into a list of numbered rules.

The PDF is laid out as a two-column table: rule number, then text. Reading it as
plain text puts some rule numbers in the middle of their own rule, which would
make citations wrong, so this reads the table cells instead.
"""
import re
from pathlib import Path

import pdfplumber

RULES_DIR = Path(__file__).parent / "data" / "rules"
PDF = RULES_DIR / "ktu_btech_regulations_2024.pdf"
FEE_POLICY = RULES_DIR / "sample_fee_policy.md"
FIRST_PAGE = 4  # pages 1 to 3 are the cover and contents

LABEL = re.compile(r"(?:R\s*)?(\d+)\s*\.\s*(\d+)")
HEADING = re.compile(r"\d+\.\s+[A-Z]")
LIST_ITEM = re.compile(r"([ivx]+\.|\([a-z\d]+\)|[•▪|])\s")


def join_lines(text):
    """Undo line wrapping, but keep each list item on its own line."""
    result = ""
    for line in filter(None, (" ".join(l.split()) for l in text.splitlines())):
        result += ("\n" if LIST_ITEM.match(line) else " ") + line if result else line
    return result


def page_blocks(page):
    """Split one page into (number cell, text) blocks, one per rule on the page.

    Small corner squares on the left border mark where each rule really starts.
    Other lines in the table are only decoration.
    """
    tables = [t for t in page.find_tables() if t.bbox[0] < 500]  # skip page-number box
    if not tables:
        return []
    table = tables[0]
    corners = sorted(r["top"] for r in page.rects
                     if abs(r["x0"] - table.bbox[0]) < 3 and r["width"] < 2 and r["height"] < 2)
    starts = [y for i, y in enumerate(corners) if i == 0 or y - corners[i - 1] > 3]
    blocks = [{"head": "", "lines": []} for _ in starts]
    for row, cells in zip(table.rows, table.extract()):
        block = blocks[max(i for i, y in enumerate(starts) if y <= row.bbox[1] + 3)]
        head, rest = cells[0] or "", cells[1:]
        if LABEL.fullmatch(head.strip()) or HEADING.match(head):
            block["head"] = head
        elif head.strip():
            rest = [head] + rest
        rest = [c for c in rest if c and c.strip()]
        if len(rest) == 1:
            block["lines"].append(rest[0])
        elif rest:
            block["lines"].append("| " + " | ".join(" ".join(c.split()) for c in rest))
    return [(b["head"].strip(), join_lines("\n".join(b["lines"]))) for b in blocks
            if b["head"].strip() or b["lines"]]


def group_blocks(pages):
    """Join blocks into rules. `pages` is a list of (page number, blocks).

    A rule can run over several pages with its number printed on only one of
    them, so an unnumbered rule stays open until its number is found.
    """
    rules, section, rule = [], "", None
    for page, blocks in pages:
        for position, (head, text) in enumerate(blocks):
            if HEADING.match(head):
                section, rule = join_lines(head), None
                continue
            found = LABEL.fullmatch(head)
            label = f"R {found[1]}.{found[2]}" if found else None
            continues = position == 0 and rule is not None and (
                label is None or rule["rule"] is None)
            if not continues:
                rule = {"rule": None, "section": section, "page": page, "text": ""}
                rules.append(rule)
            rule["rule"] = rule["rule"] or label
            rule["text"] = join_lines(rule["text"] + "\n" + text)

    # Blocks that never got a number: tables inside a rule, and section openings.
    merged = []
    for rule in rules:
        if rule["rule"] is None and merged and merged[-1]["section"] == rule["section"]:
            merged[-1]["text"] += "\n" + rule["text"]
        else:
            rule["rule"] = rule["rule"] or f"Section {rule['section'].split('.')[0]} opening"
            merged.append(rule)
    return merged


def read_pdf(path=PDF):
    if not path.exists():
        raise FileNotFoundError("No rulebook yet. Run get_rulebook.py first.")
    pages, intro = [], []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages[FIRST_PAGE - 1:], FIRST_PAGE):
            pages.append((number, page_blocks(page)))
            if number <= FIRST_PAGE + 1:  # the definitions come before the table
                tables = [t for t in page.find_tables() if t.bbox[0] < 500]
                bottom = tables[0].bbox[1] if tables else page.height - 60
                intro.append(page.crop((0, 60, page.width, bottom)).extract_text())
    definitions = {"rule": "Definitions", "section": "Preamble", "page": FIRST_PAGE,
                   "text": join_lines("\n".join(intro))}
    return [definitions] + group_blocks(pages)


def read_fee_policy(path=FEE_POLICY):
    rules = []
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]:
        title, text = block.split("\n", 1)
        number, name = re.match(r"(F \d+) (.+)", title).groups()
        rules.append({"rule": number, "section": "Sample Fee Policy", "page": None,
                      "text": f"{name}: {join_lines(text)}"})
    return rules


def read_all():
    return read_pdf() + read_fee_policy()
