"""Technical-term-aware text normalisation and tokenisation (standard library only).

Unlike generic NLP cleaning, punctuation that carries meaning in technology
names is preserved: ``C++``, ``C#``, ``.NET``, ``Node.js``, ``CI/CD``.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Dict, List

STOPWORDS = frozenset("""
a about above across after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each either etc few for from further
had has have having he her here hers him his how i if in into is it its itself just least less may me
might more most must my no nor not now of off on once only or other our ours out over own per please
same shall she should so some such than that the their theirs them then there these they this those
through to too under until up upon us very via was we well were what when where which while who whom
why will with within without would yet you your yours
ability able strong excellent good great solid proven demonstrated hands experience experienced
knowledge understanding work working worked role candidate candidates team teams year years plus
including include includes using use used new skills skill required requirements preferred
responsibilities responsible looking join company ideal opportunity environment across related
""".split())

_SPACE = re.compile(r"[ \t\u00a0]+")
_BULLETS = re.compile(r"[\u2022\u25cf\u25aa\u25a0\u2023\u2043\u25e6\uf0b7\uf0a7]")
# A token: optional leading dot (.net), alnum core, inner . - / joins (node.js, ci/cd), trailing ++ or #
_TOKEN = re.compile(r"\.?[a-z0-9][a-z0-9]*(?:[.\-/][a-z0-9]+)*(?:\+\+|#)?")
_PLURAL_KEEP = frozenset({"redis", "kubernetes", "analysis", "basis", "thesis", "axis", "crisis", "diagnosis",
                          "emphasis", "hypothesis", "synthesis", "status", "gas", "sas", "ios", "macos", "chaos",
                          "pandas", "postgres", "aws", "devops", "mlops", "dataops", "jenkins", "keras", "sales"})
_SHORT_KEEP = frozenset({"c", "r", "go", "ai", "ml", "ui", "ux", "qa", "js", "ts", "bi", "ci", "cd", "c#", "c++", "f#", "os", "db"})


def normalize_text(text: str) -> str:
    """Unicode-normalise, unify bullets/dashes/whitespace while keeping line breaks."""
    text = unicodedata.normalize("NFKC", text or "")
    text = _BULLETS.sub(" ", text)
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = "".join(ch if (ch.isprintable() or ch in "\n\t") else " " for ch in text)
    lines = [_SPACE.sub(" ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def split_lines(text: str) -> List[str]:
    """Split normalised text into evidence-sized units (lines, then long lines into sentences)."""
    units: List[str] = []
    for line in normalize_text(text).split("\n"):
        if len(line) <= 220:
            units.append(line)
        else:
            units.extend(part.strip() for part in re.split(r"(?<=[.;!?])\s+", line) if part.strip())
    return units


def _stem(token: str) -> str:
    """Plural folding only (``apis`` -> ``api``, ``libraries`` -> ``library``).

    Deliberately conservative: aggressive stemming corrupts technology names.
    """
    if not token.isalpha() or len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith(("ss", "us")) and token not in _PLURAL_KEEP:
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Lowercase tokens with technical punctuation preserved and stop-words removed."""
    tokens = []
    for raw in _TOKEN.findall(normalize_text(text).lower()):
        token = raw.rstrip(".-/")
        if not token or token in STOPWORDS or token.isdigit():
            continue
        if len(token) < 3 and token not in _SHORT_KEEP:
            continue
        tokens.append(_stem(token))
    return tokens


def term_weights(text: str, max_terms: int = 60) -> Dict[str, float]:
    """Sublinear term-frequency weights (1 + ln tf) for the most emphasised terms."""
    counts = Counter(tokenize(text))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:max_terms]
    return {term: 1.0 + math.log(count) for term, count in ranked}


def cosine_tf(text_a: str, text_b: str) -> float:
    """Cosine similarity of sublinear-TF vectors; diagnostic only, independent of batch."""
    a = {t: 1.0 + math.log(c) for t, c in Counter(tokenize(text_a)).items()}
    b = {t: 1.0 + math.log(c) for t, c in Counter(tokenize(text_b)).items()}
    dot = sum(weight * b[t] for t, weight in a.items() if t in b)
    norm = math.sqrt(sum(w * w for w in a.values())) * math.sqrt(sum(w * w for w in b.values()))
    return dot / norm if norm else 0.0
