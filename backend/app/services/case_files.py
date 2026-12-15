"""Reads test cases in bulk from JSON, CSV or ZIP.

JSON  a list of {"input", "expected_output", "is_public", "weight"}
CSV   the same names as columns
ZIP   pairs such as 01.in and 01.out; names starting with "public" become public test cases
"""
import csv
import io
import json
import zipfile

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.schemas import CaseText

MAX_CASES, MAX_BYTES = 200, 20_000_000


class CaseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: CaseText
    expected_output: CaseText
    is_public: bool = False
    weight: float = Field(default=1, ge=0, le=1000)


class BadFile(Exception):
    pass


def _from_zip(raw: bytes) -> list[dict]:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_BYTES:
            raise BadFile("The unpacked files are too large")
        names = sorted(n for n in archive.namelist() if n.endswith(".in"))
        missing = [n for n in names if n[:-3] + ".out" not in archive.namelist()]
        if missing:
            raise BadFile(f"{missing[0]} has no matching .out file")
        return [{"input": archive.read(n).decode(), "expected_output": archive.read(n[:-3] + ".out").decode(),
                 "is_public": n.rsplit("/", 1)[-1].startswith("public")} for n in names]


def read_cases(filename: str, raw: bytes) -> list[CaseBody]:
    if len(raw) > MAX_BYTES:
        raise BadFile("The file is larger than 20 MB")
    kind = filename.lower().rsplit(".", 1)[-1]
    try:
        if kind == "json":
            rows = json.loads(raw)
        elif kind == "csv":
            csv.field_size_limit(MAX_BYTES)
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        elif kind == "zip":
            rows = _from_zip(raw)
        else:
            raise BadFile("Use a .json, .csv or .zip file")
        cases = TypeAdapter(list[CaseBody]).validate_python(rows)
    except ValidationError as error:
        first = error.errors()[0]
        raise BadFile(f"Test case {first['loc'][0] + 1 if first['loc'] else ''}: {first['msg']}") from None
    except (ValueError, csv.Error, zipfile.BadZipFile, RuntimeError):
        raise BadFile("The file could not be read. Check its format.") from None
    if not cases or len(cases) > MAX_CASES:
        raise BadFile(f"The file must contain 1 to {MAX_CASES} test cases")
    return cases
