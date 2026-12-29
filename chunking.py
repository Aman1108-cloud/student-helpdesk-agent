"""Two ways to cut the rules into passages for searching.

fixed:   windows of equal length that ignore where rules start and end
by_rule: one passage per rule, split only when a rule is very long
"""
SIZE = 800      # characters in a fixed window
OVERLAP = 150   # characters shared by neighbouring windows
MAX_RULE = 1500


def fixed(rules, size=SIZE, overlap=OVERLAP):
    text, spans = "", []
    for rule in rules:
        start = len(text)
        text += f"{rule['rule']} {rule['text']}\n\n"
        spans.append((start, len(text), rule["rule"]))
    chunks, start = [], 0
    while start < len(text):
        end = start + size
        touched = [name for s, e, name in spans if s < end and e > start]
        chunks.append({"rules": touched, "text": text[start:end].strip()})
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def by_rule(rules, limit=MAX_RULE):
    chunks = []
    for rule in rules:
        header = f"{rule['rule']} ({rule['section']})\n"
        part = ""
        for line in rule["text"].split("\n"):
            if part and len(part) + len(line) > limit:
                chunks.append({"rules": [rule["rule"]], "text": header + part.strip()})
                part = ""
            part += line + "\n"
        chunks.append({"rules": [rule["rule"]], "text": header + part.strip()})
    return chunks


STRATEGIES = {"fixed": fixed, "by_rule": by_rule}
