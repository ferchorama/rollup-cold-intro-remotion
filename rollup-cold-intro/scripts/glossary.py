#!/usr/bin/env python3
"""Proofread caption or script text against the crypto glossary (RULE 047).

Reports likely ticker/name mistakes. Never rewrites files.

Usage:
  python scripts/glossary.py words_C.json
  python scripts/glossary.py project_C.json
  python scripts/glossary.py --text "I need everything soul"
  python scripts/glossary.py LINE_SETS.md captions.srt
  python scripts/glossary.py words_A.json --project project_A.framed.json
  python scripts/glossary.py words_A.json --names Illia Polosukhin

Names: the guest and host names in a project's `cards` (name, hosts) are the spelling of record.
Any caption word that is a near miss of one (same first letter, similar letters, not identical)
is flagged, e.g. ASR "Ilya" for the guest "Illia" (Illia NEAR, 2026-12-10: shipped in a host's
"Ilya, do you think..." caption). A project file given as a positional argument contributes its
cards too.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# token (lowercase) -> (suggested, why)
CONFUSIONS = {
    "soul": ("SOL", "Solana ticker, not the English word 'soul'"),
    "souls": ("SOL", "Solana ticker"),
    "sohl": ("SOL", "Solana ticker"),
    "etherium": ("Ethereum", "common misspelling"),
    "ethereom": ("Ethereum", "common misspelling"),
    "salana": ("Solana", "common misspelling"),
    "solanna": ("Solana", "common misspelling"),
    "defy": ("DeFi", "DeFi, not 'defy'"),
    "validater": ("validator", "common misspelling"),
    "airdrop": None,  # already correct; listed for completeness
}

# lowercase forms that should appear in capitals when used as tickers
TICKERS = ("SOL", "ETH", "BTC", "USDC", "USDT", "USD", "NFT", "DAO", "L2")

# names we only flag when clearly misspelled (handled in CONFUSIONS)
SKIP_AS_WORD = {"airdrop"}


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        # Prefer human-facing caption / script fields when present.
        prefer = ("text", "script", "word", "caption", "display", "line")
        hit = False
        for k in prefer:
            if k in obj and isinstance(obj[k], str):
                hit = True
                yield obj[k]
        if not hit:
            for v in obj.values():
                yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def extract_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        return "\n".join(_iter_strings(data))
    return raw


def names_from_project(data) -> list[str]:
    """Spelling-of-record names from a project's cards: guest name words and host names."""
    out: list[str] = []
    cards = data.get("cards") if isinstance(data, dict) else None
    if not isinstance(cards, dict):
        return out
    name = cards.get("name")
    for part in (name if isinstance(name, list) else str(name or "").split()):
        out.append(str(part))
    hosts = cards.get("hosts")
    if isinstance(hosts, dict):
        out.extend(str(v) for v in hosts.values())
    return [n for n in (x.strip() for x in out) if len(n) >= 3]


def check_names(text: str, names: list[str], source: str = "text") -> list[dict]:
    """Flag near misses of the spelling-of-record names (case-insensitive, first letter must match)."""
    from difflib import SequenceMatcher
    canon = {n.lower(): n[:1].upper() + n[1:].lower() if n.isupper() else n for n in names}
    findings: list[dict] = []
    for m in _TOKEN.finditer(text):
        token = m.group(0)
        low = token.lower()
        if "'" in token or len(low) < 4 or low in canon:
            continue
        # ASR capitalises names; a lowercase word must be a much closer miss to count.
        need = 0.65 if token[0].isupper() else 0.85
        for key, shown in canon.items():
            if low[0] != key[0] or abs(len(low) - len(key)) > 2:
                continue
            if SequenceMatcher(None, low, key).ratio() >= need:
                findings.append({"source": source, "found": token, "suggest": shown,
                                 "why": "near miss of a name on the cards (cards spelling wins)",
                                 "index": m.start()})
                break
    return findings


_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9']*")


def check_text(text: str, source: str = "text") -> list[dict]:
    findings: list[dict] = []
    for m in _TOKEN.finditer(text):
        token = m.group(0)
        low = token.lower()
        if low in SKIP_AS_WORD:
            continue
        if low in CONFUSIONS and CONFUSIONS[low]:
            suggested, why = CONFUSIONS[low]
            findings.append({
                "source": source,
                "found": token,
                "suggest": suggested,
                "why": why,
                "index": m.start(),
            })
            continue
        for ticker in TICKERS:
            if low == ticker.lower() and token != ticker:
                # Allow normal English "sold" etc. already handled; "eth"/"btc" mid-case.
                if ticker in {"SOL", "ETH", "BTC", "USDC", "USDT", "USD", "NFT", "DAO", "L2"}:
                    # Don't flag "sold", "soul" is already in CONFUSIONS.
                    if token.isalpha() and token.lower() not in {t.lower() for t in TICKERS}:
                        continue
                    findings.append({
                        "source": source,
                        "found": token,
                        "suggest": ticker,
                        "why": f"ticker should be written {ticker}",
                        "index": m.start(),
                    })
                break
    return findings


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__.strip(), file=sys.stderr)
        return 0 if argv else 2
    findings: list[dict] = []
    names: list[str] = []
    texts: list[tuple[str, str]] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--names":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                names.append(argv[i]); i += 1
            continue
        if argv[i] == "--project":
            if i + 1 >= len(argv):
                print("glossary.py: --project needs a file", file=sys.stderr)
                return 2
            names.extend(names_from_project(json.loads(Path(argv[i + 1]).read_text(encoding="utf-8"))))
            i += 2
            continue
        if argv[i] == "--text":
            if i + 1 >= len(argv):
                print("glossary.py: --text needs a string", file=sys.stderr)
                return 2
            findings.extend(check_text(argv[i + 1], source="--text"))
            texts.append((argv[i + 1], "--text"))
            i += 2
            continue
        path = Path(argv[i])
        if not path.is_file():
            print(f"glossary.py: not a file: {path}", file=sys.stderr)
            return 2
        text = extract_text(path)
        findings.extend(check_text(text, source=str(path)))
        texts.append((text, str(path)))
        if path.suffix.lower() == ".json":
            try:
                names.extend(names_from_project(json.loads(path.read_text(encoding="utf-8"))))
            except json.JSONDecodeError:
                pass
        i += 1
    if names:
        for text, src in texts:
            findings.extend(check_names(text, names, source=src))
    if not findings:
        print("glossary: OK (no known ticker/name issues)")
        return 0
    print(f"glossary: {len(findings)} possible issue(s)")
    for f in findings:
        print(f"  [{f['source']}] {f['found']!r} -> {f['suggest']}  ({f['why']})")
    return 1


if __name__ == "__main__":
    sys.exit(main())
