#!/usr/bin/env python3
"""Fail if publicly served site files contain retired or incorrect claims.

Usage: python3 scripts/check_claims.py [repo-root]
PDFs are historical documents and are not scanned.
"""
import html
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
TEXT = {".html", ".htm", ".xml", ".js", ".css", ".json", ".toml", ".svg", ".txt"}
NOT_SITE = {"DEPLOYMENT.md", "README.md"}

RULES = [
    ("partner fee share", r"\b25\s*%[^.!?]{0,100}\b(platform fees?|partner\w*)", True),
    ("partner fee share", r"\b(partner\w*)[^.!?]{0,100}\b(25\s*%|twenty[- ]five percent|1\.4725\s*%)", True),
    ("partner fee share", r"1\.4725\s*%|claim your partner link|twenty[- ]five percent of (the )?collected", True),
    ("fee split", r"\b(fee[- ]splits?|four[- ](way|bucket)|four equal\b|25%\s*of fees each)|(fees?|5\.89%)[^.!?]{0,100}\b(split|divided|allocated|routed)\b|\b(split|divided|allocated)\b[^.!?]{0,60}\b(fees?|buckets?)\b", True),
    ("buy/burn", r"\bbuy\s*(?:/|\+|-|and|&)\s*(?:and\s*)?burn\b|\bbuy[- ]and[- ]burn\b|market[- ]buys? and burns?|buy\s+and\s+burn", True),
    ("custody", r"\bnon[- ]?custodial\b|\bself[- ]custod(?:y|ial)\b|\buser[- ]controlled wallets?\b", True),
    ("LP rewards", r"\bLP(?:[- ]token)?\s+rewards?\b|\breward bucket\b|\bplatform[- ]fee rewards?\b|\brewards?\b[^.!?]{0,100}\b(?:from|funded by)\b[^.!?]{0,50}\bfees?\b|\bfees?\b[^.!?]{0,100}\bLP\b", True),
    ("retired $147 offer", r"\$\s?147(?:\.00)?\b|\b147\s*(?:USD|dollars)\b", True),
    ("Enforcer fee", r"\bEnforcer\b[^.!?]{0,120}\b(?:fee|fees|costs?|charges?)\b[^.!?]{0,30}(?:\d+(?:\.\d+)?\s*%|\$\s?\d|\d+\s*XRP)|(?:\d+(?:\.\d+)?\s*%|\$\s?\d+|\d+\s*XRP)[^.!?]{0,60}\bEnforcer\b[^.!?]{0,30}\b(?:fee|fees|costs?)\b|\bEnforcer\b[^!?]{0,100}\b(?:include|includes|charge|charges|costs?|has|have)\b[^!?]{0,40}\b(?:a |an )?(?:platform )?fee\b", True),
]

# These public-copy rules apply even when the wording is a denial of an internal
# arrangement. Preserve the existing legal text in /company/terms/.
STRICT_RULES = [
    ("fee routing", r"\b(?:fee|fees|economic|documented)\s+routing\b|\bfee-routing\b|\brouting model\b|\bhow it routes\b|"
     r"\b(?:fees?|5\.89%)\b[^.!?]{0,100}\b(?:rout(?:e|ed|es|ing)|separated|distributed|distribution|proceeds)\b|"
     r"\broute[sd]?\s+(?:applicable\s+|platform\s+|service\s+)*fees\b|"
     r"\b(?:fee proceeds|use of proceeds|proceeds support|collected fees|fee participation)\b|"
     r"\b(?:supports?|supporting|to support)\s+(?:general |ongoing )?business operations\b|"
     r"\bwallet[- ]splits?\b|\bbuy\s*/\s*burn\b|\bpartner split\b|\bpartner and ecosystem routing\b"),
    ("affiliate or partner payout", r"\b(?:affiliates?|partners?|referr(?:al|als|er|ers))\b[^.!?]{0,100}\b(?:earn\w*|receiv\w*|payouts?|paid|commissions?|revenue|share of|percentage|rewards?)\b|"
     r"\b(?:earn\w*|payouts?|commissions?|revenue share)\b[^.!?]{0,80}\b(?:Trustless(?: Network)?\s+)?(?:affiliates?|partners?|referrals?)\b|"
     r"\bTrustless(?: Network)? partner link\b|\brevenue[- ]sharing\b"),
    ("review timer start", r"\b(?:review (?:clock|window|period|timer)|48[- ]hour(?: review)?(?: window| timer| period)?)\b[^.!?]{0,40}\b(?:starts?|begins?|opens?)\b[^.!?]{0,50}\b(?:deliver\w*|submi\w*)|"
     r"\b(?:deliver\w*|submi\w*)\b[^.!?]{0,60}\b(?:and|then)\s+(?:the\s+)?review(?: clock| window| period| timer)?\s+(?:starts?|begins?)\b|"
     r"\bstart(?:s|ing)?\s+(?:the\s+)?review\s+from\s+(?:recorded\s+)?delivery\b|"
     r"\bdelivered means review can begin\b"),
]

NEG = re.compile(r"\b(?:no|not|never|without|neither|nor|none|doesn.t|don.t|isn.t|aren.t|discontinued|retired|inactive|no longer|former(?:ly)?|removed)\b", re.I)

def tracked():
    try:
        out = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], stderr=subprocess.DEVNULL)
        return sorted(set(x for x in out.decode().split("\0") if x))
    except (subprocess.CalledProcessError, FileNotFoundError):
        return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts)

def retired_paths():
    ht = root / ".htaccess"
    result = set()
    if ht.exists():
        for line in ht.read_text(errors="ignore").splitlines():
            m = re.match(r"\s*Redirect\s+(?:301|permanent|gone|410)\s+/([^/\s]+\.html)(?:\s|$)", line, re.I)
            if m:
                result.add(m.group(1))
    return result

def segments(text, suffix):
    if suffix in {".html", ".htm", ".svg"}:
        # Keep metadata, structured data and inline scripts: search engines and
        # browsers can expose those too. Strip CSS only.
        text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.S | re.I)
        metas = []
        for tag in re.findall(r"<(?:meta|img)\b[^>]*>", text, flags=re.I):
            metas.extend(re.findall(r'\b(?:content|alt)\s*=\s*["\']([^"\']*)["\']', tag, flags=re.I))
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"</(?:p|h[1-6]|li|div|section|article|title|span|a|td|th|summary|details)>|<br\s*/?>", "\n", text, flags=re.I)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        text += "\n" + "\n".join(html.unescape(m) for m in metas)
    else:
        text = html.unescape(text)
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            for s in re.split(r"(?<=[.!?])\s+|[;]\s*", line):
                if s:
                    yield s

def allowed_context(path, name, sentence, match):
    # A direct denial before the claim, within the same sentence, is permitted.
    before = sentence[:match.start()]
    inside = match.group(0)
    clause = re.split(r"\b(?:but|however|although)\b", before, flags=re.I)[-1]
    if NEG.search(clause[-110:]):
        # "Not only" is not a denial.
        if not re.search(r"\bnot only\b", clause[-110:], re.I):
            return True
    # Negations inside the matched phrase, e.g. "fees are not split".
    if re.search(r"\b(?:no|not|never|without|discontinued|retired|inactive|no longer)\b", inside, re.I):
        return True
    after = sentence[match.end():match.end()+70]
    if re.match(r"[^.!?]{0,60}\b(?:is|are|was|were|has been|have been)\s+(?:not active|inactive|discontinued|retired|no longer|removed)\b", after, re.I):
        return True
    if name == "retired $147 offer" and re.search(r"\b(?:discontinued|retired|no longer available)\b", sentence, re.I):
        return True
    if name == "LP rewards" and re.search(r"\b(?:discontinued|retired|not active)\b", sentence, re.I):
        return True
    if path == "sitemap.xml" or path == ".htaccess":
        # URLs and redirect directives identify pages; they are not claims.
        if name == "custody" and "/resources/guides/custodial-vs-non-custodial-crypto-escrow/" in sentence:
            return True

    # Educational comparisons describe custody models in general.
    if name == "custody" and path.startswith("resources/guides/"):
        if not re.search(r"\b(?:Trustless(?: Payments| Network)?|we|our|our service)\b[^.!?]{0,100}\b(?:is|are|uses?|provides?|offers?)\b[^.!?]{0,60}(?:non[- ]?custodial|self[- ]custod)", sentence, re.I):
            if "trustless" not in sentence.lower() or re.search(r"\b(?:vs\.?|versus|compare|comparison|custodial (?:and|or) non[- ]?custodial)\b", sentence, re.I):
                return True
    # Milestone percentages are payment schedules, not fee allocations.
    if name == "partner fee share" and not re.search(r"partner|platform fee|1\.4725", inside, re.I):
        return True
    return False

def check(path, text):
    findings = []
    suffix = Path(path).suffix.lower()
    seen = set()
    for sentence in segments(text, suffix):
        # Normalize typographic hyphens.
        sentence = sentence.replace("\u2011", "-").replace("\u2010", "-")
        if path != "company/terms/index.html":
            for name, pattern in STRICT_RULES:
                if re.search(pattern, sentence, re.I):
                    key = (name, sentence)
                    if key not in seen:
                        seen.add(key)
                        findings.append((path, name, sentence))
        for name, pattern, _ in RULES:
            for m in re.finditer(pattern, sentence, re.I):
                if allowed_context(path, name, sentence, m):
                    continue
                key = (name, sentence)
                if key not in seen:
                    seen.add(key)
                    findings.append((path, name, sentence))
                break
    return findings

def main():
    retired = retired_paths()
    findings = []
    count = 0
    for path in tracked():
        p = root / path
        if not p.is_file() or path.startswith(("scripts/", ".github/")) or path in NOT_SITE:
            continue
        if path in retired:
            continue
        if p.suffix.lower() not in TEXT and path != ".htaccess":
            continue
        count += 1
        findings.extend(check(path, p.read_text(encoding="utf-8", errors="ignore")))
    for path, name, sentence in findings:
        print(f"{path}: [{name}] {sentence[:300]}")
    if findings:
        print(f"FAIL: {len(findings)} prohibited claim(s) in {count} checked files.")
        return 1
    print(f"PASS: no prohibited claims in {count} checked files ({len(retired)} redirected/gone legacy paths skipped).")
    return 0

if __name__ == "__main__":
    sys.exit(main())
