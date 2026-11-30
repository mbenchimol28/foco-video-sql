import csv
import io
import re
from zipfile import ZipFile

from .core import integers


def public_rows(source):
    if source.suffix.lower() == ".zip":
        with ZipFile(source) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
            if len(names) != 1:
                raise ValueError("A fonte pública deve conter exatamente um CSV.")
            with archive.open(names[0]) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
                yield from csv.DictReader(text)
    else:
        with source.open(encoding="utf-8-sig", newline="") as text:
            yield from csv.DictReader(text)


def seconds(value):
    parsed = integers(value)
    if parsed is not None:
        return parsed
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match or not any(match.groups()):
        return None
    hour, minutes, sec = (int(unit or 0) for unit in match.groups())
    return hour * 3600 + minutes * 60 + sec
