"""Paleoscope years BP for phase claims whose bounds repeat a calendar year from their own words.

Paleoscope counts "BP" back from REFERENCE_YEAR, 2000 CE (close to b2k), as the catalogue and
docs/atlas.md do, not from the radiocarbon convention of 1950. A model asked for these years sometimes
copies the calendar year instead: "inscribed in 1984" stored as 1984.

to_bp converts a bound only when it equals a year the claim's note or quote writes as a calendar year:
with an explicit era (AD 800, 1170 CE, 1100-700 BCE) or a date cue directly before a four-digit year
("in 1586", "since 1992", "June 2013", "from 1990 to 1995"). AD/CE becomes REFERENCE_YEAR - year and
BCE/BC becomes year + REFERENCE_YEAR. A number written as BP anywhere in the text (BP, cal BP, cal. yr BP,
a ± error, b2k, ka, years old, years ago, years before present, radiocarbon years, years since) is
already BP and is never converted. When in doubt the value stays: a bare number, a range with only one
written year, or a value whose converted counterpart is also written in the text (ambiguous).

Converting twice gives the same result as converting once: a converted value is never written in the
text, so a second pass finds nothing to convert.

Events after MODERN_AFTER (1950) are modern history, not occupation phases: a phase wholly after it
becomes an undated observation. A phase that starts before 1950 and ends after REFERENCE_YEAR keeps its
date with the young bound clamped to 0. That rule is about content and does not move with the reference.
"""
from datetime import date
import re

# The one place the reference year is set; standard radiocarbon BP would be 1950.
REFERENCE_YEAR = 2000
# Phases wholly after this calendar year are modern history (listings, closures, new authorities).
MODERN_AFTER = 1950
# Dating wording for the extraction prompts (flagship, Curiosity v3 site runs), from the two values above.
DATING = (f"a range in years before {REFERENCE_YEAR} (a BCE year plus {REFERENCE_YEAR}, a CE year subtracted from "
          f"{REFERENCE_YEAR}, present 0). Never write a calendar year as the range. An event after {MODERN_AFTER}, such "
          "as a listing, road closure or new authority, is modern history: record it as an observation, not a phase.")

_JOIN = r'\s*(?:[–—-]|to|and)\s*'
_RANGE = r'(?:' + _JOIN + r'\d{1,5})?'
_AFTER_BP = re.compile(_RANGE + r'\s*(?:(?:±|\+/-|\+-)\s*\d+\s*)?(?:cal(?:ibrated)?\.?\s*(?:yrs?\.?\s*)?BP\b|BP\b|B\.P\.'
                       r'|b2k\b|ka\b|kya\b|kyr\b|(?:radiocarbon|calendar|calibrated|cal\.?)\s+years'
                       r'|(?:years?|yrs?\.?)\s+(?:old|ago|BP|since|before\s+(?:present|\d{4})))', re.I)
_AFTER_BCE = re.compile(_RANGE + r'\s*(?:BCE|BC|B\.C\.)(?![A-Za-z])')
_AFTER_CE = re.compile(_RANGE + r'\s*(?:CE|AD|A\.D\.)(?![A-Za-z])')
_BEFORE_CE = re.compile(r'(?:\bAD|\bA\.D\.|\bCE)\s*(?:\d{1,5}' + _JOIN + r')?$')
_MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
# A date cue directly before a four-digit year, possibly as the second year of a range.
_CUE = re.compile(r'(?:\b(?:[Ii]n|[Oo]n|[Ss]ince|[Uu]ntil|[Tt]ill|[Bb]y|[Dd]uring|[Ff]rom|[Bb]etween|[Cc]irca|c\.|ca\.)'
                  r'|\b(?:' + _MONTHS + r')(?:\s+\d{1,2},?)?)\s+(?:\d{4}' + _JOIN + r')?$')
# A count rather than a year: "in 1500 houses", "1500 people", "300 m", "1200 years".
_COUNT = re.compile(r'\s+(?:[a-z]+s\b|people|men|women|m\b|km\b|cm\b|metres|meters|feet|ft\b|tons|tonnes|kg\b|years?\b)')


def _hits(value, text):
    return re.finditer(r'(?<![\d.,])%d(?![\d]|[.,]\d)' % value, text)


def _era(value, text):
    """'bp', 'bce' or 'ce' for how the text writes the number, BP first; None when it is never written as a
    calendar year with an era or a date cue."""
    found = set()
    for m in _hits(value, text):
        after, before = text[m.end():m.end() + 40], text[max(0, m.start() - 30):m.start()]
        if _AFTER_BP.match(after):
            found.add('bp')
        elif _AFTER_BCE.match(after):
            found.add('bce')
        elif _AFTER_CE.match(after) or _BEFORE_CE.search(before):
            found.add('ce')
        elif 1000 <= value <= date.today().year and _CUE.search(before) and not _COUNT.match(after):
            found.add('ce')
    return next((era for era in ('bp', 'bce', 'ce') if era in found), None)


def to_bp(kind, young, old, text):
    """(kind, young, old) with calendar years in a phase converted to years before REFERENCE_YEAR, bounds
    ordered, and modern history made an undated observation; see the module docstring. Idempotent."""
    if kind != 'phase':
        return kind, young, old
    if type(young) is not int or type(old) is not int or young < 0 or old < 0:
        return 'observation', -1, -1
    text = str(text or '')
    found = [_era(value, text) for value in (young, old)]
    if all(era in ('bce', 'ce') for era in found):
        out = [value + REFERENCE_YEAR if era == 'bce' else REFERENCE_YEAR - value
               for value, era in zip((young, old), found)]
        # Ambiguous when the converted value is itself written: "AD 800 to 1200" with 1200.
        if not any(new != value and next(_hits(new, text), None) for new, value in zip(out, (young, old))):
            young, old = out
    young, old = sorted((young, old))
    if REFERENCE_YEAR - old > MODERN_AFTER:
        return 'observation', -1, -1
    return 'phase', max(young, 0), old


EARTH_YEAR = 1950


def earth_bounds(row, *, catalogue=False):
    """Project a stored phase onto the Earth timeline. Never calibrate a measurement."""
    bounds = row['young'], row['old']
    text = ' '.join(str(row.get(k) or '') for k in ('evidence', 'note', 'quote'))
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    # The source may already use cal BP, conventional BP, or a calendar conversion
    # based on 1950. Keep those, even when a calendar equivalent is also cited.
    text = re.sub(r'\bcal\.?\s+(?=BCE?\b)', '', text)
    offset = REFERENCE_YEAR - EARTH_YEAR
    corrected = tuple(max(0, n - offset) for n in bounds)
    if re.search(r'\b(?:b2k|years before 2000)\b', text, re.I):
        return corrected

    # Some stored phases add the catalogue offset even to published cal BP dates.
    if all(_era(n, text) == 'bp' for n in bounds):
        return bounds
    if all(_era(n, text) == 'bp' for n in corrected):
        return corrected

    def matches(value, anchor):
        return _era(abs(value-anchor), text) == ('bce' if value > anchor else 'ce')

    if all(matches(n, EARTH_YEAR) for n in bounds):
        return bounds
    if any(matches(n, REFERENCE_YEAR) for n in bounds):
        # A mixed range can give one end as an age and the other as a calendar year.
        return tuple(sorted(n if _era(n, text) == 'bp' else new for n, new in zip(bounds, corrected)))
    if re.search(r'\b(?:BP|kyr|kya|ka|years ago|years old|radiocarbon years)\b', text, re.I):
        return bounds
    if catalogue and not re.search(r'\b(?:BCE?|CE|AD|centur\w*|reign\w*|dynasty|rul(?:ed|er))\b', text, re.I):
        # Dated inscriptions can give CE years without spelling out the era.
        if not any(n < REFERENCE_YEAR and next(_hits(REFERENCE_YEAR - n, text), None) for n in bounds):
            return bounds
    return corrected


def align_sites(sites):
    """Run once on fresh API and static-export rows, keeping the stored catalogue intact."""
    for site in sites:
        claims = {r['id']: r for r in site.get('research', []) if r['kind'] == 'phase'}
        for phase in site['phases']:
            if phase.get('young') is None or phase.get('basis') == 'Catalogue estimate':
                continue
            claim = claims.get(phase.get('claim'))
            phase['young'], phase['old'] = earth_bounds(claim or phase, catalogue=not claim)
            if claim:
                claim['young'], claim['old'] = phase['young'], phase['old']
