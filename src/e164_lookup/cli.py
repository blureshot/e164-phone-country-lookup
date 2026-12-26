"""Command line interface: single numbers or a CSV column."""

import argparse
import csv
import json
import sys

from . import __version__
from .core import parse, countries

FIELDS = ["valid", "reason", "e164", "calling_code", "region", "country", "national_number",
          "national", "international", "extension"]


def _row(r):
    d = r.as_dict()
    return {k: ("" if d[k] is None else d[k]) for k in FIELDS}


def _run_csv(args):
    src = open(args.csv, newline="", encoding="utf-8-sig") if args.csv != "-" else sys.stdin
    reader = csv.DictReader(src)
    if not reader.fieldnames or args.column not in reader.fieldnames:
        sys.stderr.write("column %r not found; columns: %s\n" % (args.column, ", ".join(reader.fieldnames or [])))
        if src is not sys.stdin:
            src.close()
        return 2
    out = open(args.output, "w", newline="", encoding="utf-8") if args.output else sys.stdout
    extra = [f for f in FIELDS if f not in reader.fieldnames]
    writer = csv.DictWriter(out, fieldnames=list(reader.fieldnames) + ["phone_" + f for f in extra])
    writer.writeheader()
    total = bad = 0
    for row in reader:
        total += 1
        r = parse(row.get(args.column) or "", args.region, args.strict)
        if not r.valid:
            bad += 1
            if args.drop_invalid:
                continue
        for k, v in _row(r).items():
            if k in extra:
                row["phone_" + k] = v
        writer.writerow(row)
    if out is not sys.stdout:
        out.close()
    if src is not sys.stdin:
        src.close()
    sys.stderr.write("%d rows, %d valid, %d invalid\n" % (total, total - bad, bad))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="e164-lookup", description="Offline E.164 phone number parser and country lookup.")
    p.add_argument("numbers", nargs="*", help="phone numbers to parse")
    p.add_argument("-r", "--region", help="default ISO region for numbers without + (for example US, GB, DE)")
    p.add_argument("--strict", action="store_true", help="accept fixed line and mobile lengths only")
    p.add_argument("--json", action="store_true", help="print JSON lines")
    p.add_argument("--csv", metavar="FILE", help="read a CSV file ('-' for stdin) and add phone_* columns")
    p.add_argument("--column", default="phone", help="CSV column with the numbers (default: phone)")
    p.add_argument("-o", "--output", help="write CSV here instead of stdout")
    p.add_argument("--drop-invalid", action="store_true", help="leave invalid rows out of the CSV output")
    p.add_argument("--countries", action="store_true", help="list calling codes and lengths")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = p.parse_args(argv)

    if args.countries:
        for c in countries():
            print("+%-4d %-4s %-6s %s" % (c.calling_code, c.region, "%d-%d" % (c.min_length, c.max_length), c.name))
        return 0
    if args.csv:
        return _run_csv(args)
    if not args.numbers:
        p.print_usage(sys.stderr)
        return 2
    code = 0
    for n in args.numbers:
        r = parse(n, args.region, args.strict)
        if not r.valid:
            code = 1
        if args.json:
            print(json.dumps(r.as_dict(), ensure_ascii=False))
        elif r.valid:
            print("%s\t%s\t%s (%s)\t%s" % (n, r.e164, r.country, r.region, r.national))
        else:
            print("%s\tINVALID\t%s" % (n, r.reason))
    return code


if __name__ == "__main__":
    sys.exit(main())
