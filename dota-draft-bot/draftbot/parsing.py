"""Parse free-form draft messages like 'enemy: am, pudge; ally: grim, cm; pos 2'."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

ENEMY_LABELS = ["enemies", "enemy", "e", "ворог", "вороги", "ворогів", "враг", "враги", "противник", "противники"]
ALLY_LABELS = ["allies", "ally", "a", "союзники", "союзник", "союз", "свої", "ми", "мы", "свои"]

_POS_RE = re.compile(r"(?<!\w)(?:positions?|pos|p|позиція|позиция|поз)\s*[:=]?\s*([1-5])(?!\d)", re.I)
_LABEL_RE = re.compile(
    r"(?<!\w)(" + "|".join(sorted(ENEMY_LABELS + ALLY_LABELS, key=len, reverse=True)) + r")\s*[:=]",
    re.I,
)


@dataclass
class ParsedDraft:
    enemies: list[str] = field(default_factory=list)
    allies: list[str] = field(default_factory=list)
    position: int | None = None


def _split_tokens(segment: str) -> list[str]:
    return [t.strip() for t in re.split(r"[,;/\n]+", segment) if t.strip()]


def parse_draft(text: str) -> ParsedDraft:
    out = ParsedDraft()
    m = _POS_RE.search(text)
    if m:
        out.position = int(m.group(1))
        text = text[: m.start()] + " ; " + text[m.end():]
    labels = list(_LABEL_RE.finditer(text))
    if not labels:
        out.enemies = _split_tokens(text)  # bare list = enemies
        return out
    for i, lm in enumerate(labels):
        end = labels[i + 1].start() if i + 1 < len(labels) else len(text)
        tokens = _split_tokens(text[lm.end():end])
        label = lm.group(1).lower()
        (out.enemies if label in ENEMY_LABELS else out.allies).extend(tokens)
    return out
