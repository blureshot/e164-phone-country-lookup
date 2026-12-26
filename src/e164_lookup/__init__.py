"""Offline ITU-T E.164 phone number parser and country lookup. Pure Python, no dependencies."""

from .core import (
    PhoneNumber,
    Country,
    parse,
    is_valid,
    to_e164,
    country_for_code,
    countries,
    calling_code_for_region,
    MAX_E164_DIGITS,
)

__version__ = "1.0.0"

__all__ = [
    "PhoneNumber",
    "Country",
    "parse",
    "is_valid",
    "to_e164",
    "country_for_code",
    "countries",
    "calling_code_for_region",
    "MAX_E164_DIGITS",
    "__version__",
]
