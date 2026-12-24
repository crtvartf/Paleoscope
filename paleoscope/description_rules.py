"""The description rule as code: the writer prompt, word lists (data/descriptions.json) and the checker.

A pure module with no dataset imports, so dataset merge and the writer (paleoscope/describe.py) share one check.
"""
import json, re
from . import atlas

MAX_SENTENCES = 5
MAX_CHARS = 600

WORDS = json.loads((atlas.BASE / 'data/descriptions.json').read_text(encoding='utf-8'))
RULES = '\n'.join(WORDS['rules'])
EVENT_RULES = '\n'.join(WORDS['event_rules'])   # catastrophes: the change itself, not its records

SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['text'],
          'properties': {'text': {'type': 'string'}}}

# Errors: never in a description. Research process, sources and the atlas's own workings.
PROCESS = re.compile(
    r"\b(wikipedia|wikimedia|commons photo|catalogue|ministry|directorate|according to|is described as|"
    r"described by|cites?|reports? that|press report|news report|the team|excavators?|archaeologists?|"
    r"researchers?|scholars?|museum|national treasure|important cultural property|designated|unesco|"
    r"world heritage|marker|the article|the source|this page|site page)\b", re.I)
# Warnings: worth a reviewer's look, never blocking.
USE_WORDS = {k: tuple(v) for k, v in WORDS['use_words'].items()}   # word -> evidence stems an observation must carry
USE = re.compile(r'\b(' + '|'.join(sorted((re.escape(w) for w in USE_WORDS), key=len, reverse=True)) + r')(s|es)?\b',
                 re.I)
LABELS = re.compile(r'\b(' + '|'.join([*map(re.escape, WORDS['labels']),
                                       *(r'\w+ ' + re.escape(w) for w in WORDS['label_suffixes'])]) + r')\b'
                    r'(?!\s+(' + '|'.join(map(re.escape, WORDS['places_after_label'])) + r'))', re.I)
AGE_AND_TASTE = re.compile(
    r"\b(oldest|earliest|first known|iconic|famous|remarkable|spectacular|impressive|finest|serene|"
    r"breathtaking|unique|mysterious)\b", re.I)
PRESENT = re.compile(r"\b(tourism|tourists?|tickets?|open(ed)? to the public|reopened|"
                     r"opened in \d{4}|visitor cent(re|er))\b", re.I)
POSSESSIVE = re.compile(r"\b[A-Z][\w-]+(?: [IVX]+)?['’]s\b")   # "Teti's pyramid": a builder's name
RECORDS = re.compile(r'\b(' + '|'.join(map(re.escape, WORDS['event_records'])) + r')\b', re.I)
EVENT_DATE = re.compile(r'\b\d[\d,.]*\s*(?:years ago|(?:cal\s*)?(?:yr\s*)?BP|BC|BCE|ka)\b|\byears ago\b')
LEAD_IN = re.compile(r'^\s*(the\s+)?[A-Z][^.]{0,60}?\b(is|was)\s+(a|an|the)\b')
NUMBER = re.compile(r'(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d])|(?<![\w.])\d+(?:\.\d+)?(?![\d])')


def sentences(text):
    """Split prose into sentences: a full stop, question or exclamation mark before a capital or the end."""
    parts = re.split(r'(?<=[.!?])["”’)]?\s+(?=[A-Z0-9"“(])', ' '.join(text.split()))
    return [p for p in parts if p.strip()]


def _numbers(text):
    return [float(n.replace(',', '')) for n in NUMBER.findall(text)]


def ungrounded(text, facts):
    """Numbers in text that appear nowhere in facts, allowing unit changes by 10, 100 or 1000 and 3% rounding."""
    known = _numbers(facts)
    words = dict(two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12,
                 twenty=20, thirty=30, forty=40, fifty=50, sixty=60, hundred=100)
    known += [v for w, v in words.items() if re.search(rf'\b{w}\b', facts, re.I)]
    missing = []
    for raw in NUMBER.findall(text):
        n = float(raw.replace(',', ''))
        if n < 10 and n == int(n) and not re.search(r'\d\s*(m|km|cm|mm|t|kg|ha)\b', text[text.find(raw):][:len(raw) + 4]):
            continue   # small counts are often written as words in the sources
        if not any(abs(n - k * f) <= 0.03 * max(abs(n), 1e-9) for k in known for f in (1, 10, 100, 1000, .1, .01, .001)):
            missing.append(raw)
    return list(dict.fromkeys(missing))


def _mask(text, names):
    for name in sorted((n for n in names if n), key=len, reverse=True):
        text = re.sub(re.escape(name), ' ', text, flags=re.I)
    return text


def check(text, *, kind='site', names=(), claims=None, facts=None, strict=False):
    """Problems with a description as {'errors': [...], 'warnings': [...]}, each a plain sentence.
    names (the site, its aliases, monuments and features) are exempt from word checks. claims are the site's
    own claims: a use word passes when an observation claim carries evidence for it. facts is the site's own
    data as text: a number missing from it is a warning, or an error when strict (model drafts)."""
    errors, warnings = [], []
    text = text if isinstance(text, str) else ''
    if not text.strip():
        return dict(errors=['the description is empty'], warnings=[])
    if len(text) > MAX_CHARS:
        errors.append(f'the description is {len(text)} characters; keep it within {MAX_CHARS}')
    count = len(sentences(text))
    if count > MAX_SENTENCES:
        errors.append(f'the description has {count} sentences; keep it to {MAX_SENTENCES}')
    words = _mask(text, names)
    found = sorted({m.group(0).lower() for m in PROCESS.finditer(words)})
    if found:
        errors.append('research-process wording does not belong in a description: ' + ', '.join(found))
    evidence = ' '.join(c.get('note', '') for c in (claims or []) if c.get('kind') == 'observation').lower()
    unsupported = []
    for m in USE.finditer(words):
        word = m.group(1).lower()
        in_name = any(re.search(rf'\b{re.escape(word)}', n, re.I) for n in names)
        if not in_name and not any(stem in evidence for stem in USE_WORDS[word]) and word not in unsupported:
            unsupported.append(word)
    if unsupported and kind == 'site':
        warnings.append('a use word with no observation claim showing that use: ' + ', '.join(unsupported))
    for pattern, what in ((LABELS, 'a culture, period or builder label'),
                          (AGE_AND_TASTE, 'an age superlative or praise'),
                          (PRESENT, 'tourism or opening wording')):
        hits = sorted({m.group(0) for m in pattern.finditer(words)})
        if hits and not (pattern is LABELS and kind == 'event'):
            warnings.append(f'{what}: ' + ', '.join(hits))
    if kind == 'event':
        records = sorted({m.group(0).lower() for m in RECORDS.finditer(words)})
        if records:
            warnings.append('lists the records that show the event (the Evidence tab has them): ' + ', '.join(records))
        if EVENT_DATE.search(words):
            warnings.append('gives the date; the card prints it in front of the text')
    owners = sorted({m.group(0) for m in POSSESSIVE.finditer(words)})
    if owners:
        warnings.append('a possessive that may name a builder or owner: ' + ', '.join(owners))
    if LEAD_IN.match(words):
        warnings.append('starts with a lead-in like "X is a"; start with the feature')
    if facts is not None:
        missing = ungrounded(text, facts)
        if missing:
            (errors if strict else warnings).append('numbers not in the site data: ' + ', '.join(missing))
    return dict(errors=errors, warnings=warnings)


def fallback(claims):
    """One observation note to stand in as a description: the first one-sentence note check() passes with no
    warnings, else the first with no errors; '' when none qualifies. A note's own words are its evidence."""
    notes = [(c.get('note') or '').strip() for c in claims if c.get('kind') == 'observation']
    notes = [n for n in notes if len(sentences(n)) == 1]
    results = [(n, check(n, claims=claims)) for n in notes]
    clean = [n for n, out in results if not out['errors'] and not out['warnings']]
    usable = [n for n, out in results if not out['errors']]
    return (clean or usable or [''])[0]
