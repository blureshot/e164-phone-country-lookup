"""Parsing and validation logic.

A number is treated as valid when it has a known country calling code and its
national significant number (NSN) has a length that the country's numbering plan
allows, and the whole number has no more than 15 digits (the E.164 limit).
Number ranges are not checked against operator allocations, so a valid result
means "well formed for that country", not "assigned to a subscriber".
"""

import re
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Tuple

from ._data import REGIONS, SHARED

MAX_E164_DIGITS = 15

_EXT_RE = re.compile(r"(?:\s*(?:;\s*ext=|ext\.?|extension|x|#)\s*(\d{1,7}))\s*$", re.IGNORECASE)
_ALLOWED_RE = re.compile(r"^[\d\s().\-/+]+$")


@dataclass(frozen=True)
class Country:
    region: str            # ISO 3166-1 alpha-2, or "001" for non-geographic codes
    name: str
    calling_code: int
    min_length: int        # NSN length, all number types
    max_length: int
    lengths: Tuple[int, ...]
    strict_lengths: Tuple[int, ...]   # fixed line and mobile only
    trunk_prefix: str


@dataclass
class PhoneNumber:
    raw: str
    valid: bool
    reason: str = ""
    e164: str = ""
    calling_code: Optional[int] = None
    region: str = ""
    country: str = ""
    national_number: str = ""
    national: str = ""
    international: str = ""
    extension: str = ""
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    candidates: List[str] = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


def _country(key):
    d = REGIONS[key]
    region = "001" if key.startswith("001+") else key
    lengths = tuple(d["lengths"])
    return Country(region, d["name"], d["code"], min(lengths), max(lengths), lengths,
                   tuple(d["strict"]) or lengths, d["trunk"])


_BY_CODE = {}
for _key in REGIONS:
    _BY_CODE.setdefault(REGIONS[_key]["code"], []).append(_key)
for _code, _keys in _BY_CODE.items():
    main = SHARED.get(_code, {}).get("main")
    _keys.sort(key=lambda k: (k != main, k))

_SHARED_RULES = {
    code: [(r, kind, re.compile(pat)) for r, kind, pat in v["rules"]]
    for code, v in SHARED.items()
}


def countries():
    """All known regions, sorted by calling code and then by region."""
    out = [_country(k) for k in REGIONS]
    return sorted(out, key=lambda c: (c.calling_code, c.region != _main_region(c.calling_code), c.region))


def _main_region(code):
    keys = _BY_CODE.get(code)
    return _country(keys[0]).region if keys else ""


def country_for_code(code):
    """Main country for a calling code, for example 44 -> United Kingdom. None if unknown."""
    keys = _BY_CODE.get(int(code))
    return _country(keys[0]) if keys else None


def calling_code_for_region(region):
    """Calling code for an ISO region code, for example "DE" -> 49. None if unknown."""
    d = REGIONS.get(region.upper())
    return d["code"] if d else None


def _split_code(digits):
    for n in (1, 2, 3):
        code = int(digits[:n]) if len(digits) >= n else None
        if code is not None and code in _BY_CODE:
            return code, digits[n:]
    return None, digits


def _pick_region(code, nsn):
    keys = _BY_CODE[code]
    if len(keys) == 1:
        return keys[0], []
    if code in _SHARED_RULES:
        for region, kind, rx in _SHARED_RULES[code]:
            if (kind == "prefix" and rx.match(nsn)) or (kind == "full" and rx.fullmatch(nsn)):
                return region, [k for k in keys]
        return keys[0], list(keys)
    # Non-geographic codes have one entry each, so this is only a safety net.
    return keys[0], list(keys)


def _national_format(key, nsn):
    d = REGIONS[key]
    if d["code"] == 1 and len(nsn) == 10:
        return "(%s) %s-%s" % (nsn[:3], nsn[3:6], nsn[6:])
    return d["trunk"] + nsn


def _clean(raw):
    text = raw.strip()
    ext = ""
    m = _EXT_RE.search(text)
    if m:
        ext = m.group(1)
        text = text[: m.start()].strip()
    return text, ext


def parse(raw, default_region=None, strict=False):
    """Parse a phone number string.

    raw             "+44 20 7946 0018", "0044 20...", "(212) 555-0123", "tel:+4930123456"
    default_region  ISO code used when the number has no "+" or international prefix
    strict          accept only fixed line and mobile lengths (drops short codes, pagers and
                    other service numbers that some plans allow)
    """
    result = PhoneNumber(raw="" if raw is None else str(raw), valid=False)
    if raw is None or not str(raw).strip():
        result.reason = "empty"
        return result
    text = str(raw).strip()
    if text.lower().startswith("tel:"):
        text = text[4:]
    text, result.extension = _clean(text)
    if not _ALLOWED_RE.match(text):
        result.reason = "invalid characters"
        return result
    if text.count("+") > 1 or ("+" in text and not text.lstrip("(").startswith("+")):
        result.reason = "misplaced +"
        return result
    has_plus = text.lstrip("(").startswith("+")
    digits = re.sub(r"\D", "", text)
    if not digits:
        result.reason = "no digits"
        return result

    region_hint = default_region.upper() if default_region else None
    if region_hint and region_hint not in REGIONS:
        raise ValueError("unknown region: %s" % default_region)

    international = has_plus
    if not international and digits.startswith("00"):
        digits, international = digits[2:], True
    elif not international and region_hint:
        idd = REGIONS[region_hint]["idd"]
        m = re.match(idd, digits) if idd else None
        if m and m.end() > 0 and m.group(0) != digits:
            rest = digits[m.end():]
            code, _ = _split_code(rest)
            if code is not None:
                digits, international = rest, True

    if international:
        code, nsn = _split_code(digits)
        if code is None:
            result.reason = "unknown country code"
            return result
    elif region_hint:
        d = REGIONS[region_hint]
        code, nsn = d["code"], digits
        trunk = d["trunk"]
        if trunk and nsn.startswith(trunk) and len(nsn) - len(trunk) in d["lengths"]:
            nsn = nsn[len(trunk):]
        elif d["code"] == 1 and len(nsn) == 11 and nsn.startswith("1"):
            nsn = nsn[1:]
    else:
        result.reason = "no country code (add + or pass default_region)"
        return result

    key, candidates = _pick_region(code, nsn)
    if region_hint and not international and REGIONS[region_hint]["code"] == code:
        key = region_hint
    c = _country(key)
    result.calling_code = code
    result.region = c.region
    result.country = c.name
    result.national_number = nsn
    result.min_length = c.min_length
    result.max_length = c.max_length
    result.candidates = [_country(k).region for k in candidates] if candidates else []

    allowed = c.strict_lengths if strict else c.lengths
    total = len(str(code)) + len(nsn)
    if not nsn:
        result.reason = "no national number"
    elif total > MAX_E164_DIGITS:
        result.reason = "longer than 15 digits"
    elif len(nsn) < c.min_length:
        result.reason = "too short for %s" % c.region
    elif len(nsn) > c.max_length:
        result.reason = "too long for %s" % c.region
    elif len(nsn) not in allowed:
        result.reason = "length %d not used in %s" % (len(nsn), c.region)
    else:
        result.valid = True
        result.e164 = "+%d%s" % (code, nsn)
        result.international = "+%d %s" % (code, nsn)
        result.national = _national_format(key, nsn)
    return result


def is_valid(raw, default_region=None, strict=False):
    return parse(raw, default_region, strict).valid


def to_e164(raw, default_region=None, strict=False):
    """E.164 string such as "+442079460018", or None when the number is not valid."""
    r = parse(raw, default_region, strict)
    return r.e164 if r.valid else None
