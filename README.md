# e164-phone-country-lookup

Offline parser and validator for international phone numbers in the ITU-T E.164 format.
Give it a number in almost any common notation and it returns the country, the ISO 3166
region code, the calling code (+1 to +998), the allowed length range for that country,
the E.164 string and a national form. Invalid strings come back with a short reason.

- Pure Python standard library, no dependencies, no network calls.
- 254 regions and non-geographic codes, including shared codes such as +1 (NANP),
  +7 (Russia and Kazakhstan) and +44 (UK, Jersey, Guernsey, Isle of Man).
- CLI for single numbers and for whole CSV files.
- Python 3.8 or newer. MIT license.

```
pip install e164-phone-country-lookup
```

## Python

```python
from e164_lookup import parse, to_e164, is_valid, country_for_code

r = parse("+44 20 7946 0018")
r.valid            # True
r.e164             # '+442079460018'
r.region           # 'GB'
r.country          # 'United Kingdom'
r.calling_code     # 44
r.national         # '02079460018'
r.min_length, r.max_length   # (7, 10) digits after the calling code

to_e164("(212) 555-0123", "US")      # '+12125550123'
to_e164("8 (495) 123-45-67", "RU")   # '+74951234567'
to_e164("011 49 30 1234567", "US")   # '+49301234567'
parse("+1 416 555 0199").region      # 'CA'
parse("+7 701 123 4567").region      # 'KZ'
is_valid("+1 212 555 012")           # False, reason 'too short for US'
country_for_code(998).name           # 'Uzbekistan'
```

Accepted input:

- `+` or `00` followed by the calling code, with spaces, dots, dashes, slashes or brackets
- `tel:` URIs
- national numbers with a trunk prefix (`020...`, `8 495...`, `1-212...`) when `default_region` is set
- the region's own exit code (`011` in the US, `810` in Russia) when `default_region` is set
- extensions written as `ext. 12`, `x12`, `#12` or `;ext=12` (returned in `extension`)

Rejected with a reason: empty strings, letters, a `+` in the middle, unknown calling codes,
numbers too short or too long for the country, lengths the plan does not use, and anything
longer than 15 digits (the E.164 maximum).

### What "valid" means

A number is valid when its calling code exists and the national significant number has a
length that the country's numbering plan allows. The tool does not check whether a range is
assigned to an operator or whether the line is in service. That keeps it fast and offline,
and it is enough to clean up a contact list before import. Some plans allow short lengths
for service numbers. Pass `strict=True` (or `--strict`) to accept fixed line and mobile
lengths only.

The national form is the trunk prefix followed by the national number. Only NANP numbers
are grouped, as `(212) 555-0123`.

## Command line

```
$ e164-lookup "+44 20 7946 0018" "+81 3 1234 5678" "12345"
+44 20 7946 0018    +442079460018    United Kingdom (GB)    02079460018
+81 3 1234 5678     +81312345678     Japan (JP)             0312345678
12345               INVALID          no country code (add + or pass default_region)

$ e164-lookup --json -r DE "0151 23456789"
$ e164-lookup --countries            # calling code, region, length range, name
```

The exit code is 1 when at least one number is invalid, so it fits shell scripts and CI.

### CSV files

```
e164-lookup --csv contacts.csv --column phone --region US -o contacts_clean.csv
```

Every row keeps its columns and gets `phone_valid`, `phone_reason`, `phone_e164`,
`phone_calling_code`, `phone_region`, `phone_country`, `phone_national_number`,
`phone_national`, `phone_international` and `phone_extension`. Add `--drop-invalid` to leave
bad rows out. A count of valid and invalid rows is printed to stderr. Use `--csv -` to read
from stdin.

## Data

The tables in `src/e164_lookup/_data.py` are generated from Google libphonenumber metadata
(Apache License 2.0, see `NOTICE`) by `tools/gen_data.py`. To refresh them:

```
pip install phonenumbers pycountry
python tools/gen_data.py src/e164_lookup/_data.py
```

`tests/test_crosscheck.py` compares the parser with libphonenumber example numbers for every
region. It runs in CI and is skipped locally when `phonenumbers` is not installed.

## Tests

```
python -m unittest discover -s tests -v
```

## Related

If you test sign-up flows that send an SMS code and need a one-time number in a given country,
[SMSRec](https://smsrec.com/?utm_source=github&utm_campaign=e164-lookup) sells single
activations for that. This library has no connection to it and works fully offline.

## License

MIT. See `LICENSE` and `NOTICE`.
