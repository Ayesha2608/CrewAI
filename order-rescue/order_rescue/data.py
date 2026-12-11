"""Small, validated CSV inputs. One inventory row per SKU; one supplier offer per ID."""
from pathlib import Path
from typing import TextIO

import pandas as pd
from pydantic import ValidationError

from .models import Inventory, Order, Supplier

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _read(source: str | Path | TextIO, model, unique_key: str):
    try:
        frame = pd.read_csv(source, dtype=str, keep_default_na=False, nrows=101, encoding="utf-8-sig")
    except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
        raise ValueError("Could not read CSV. Use a UTF-8 file with a header row.") from exc
    expected = set(model.model_fields)
    missing = expected - set(frame.columns)
    extra = set(frame.columns) - expected
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))
    if extra:
        raise ValueError("Unexpected CSV columns: " + ", ".join(sorted(extra)))
    if frame.empty or len(frame) > 100:
        raise ValueError("Use between 1 and 100 rows per CSV.")
    records, identifiers = [], set()
    for row_number, row in enumerate(frame.to_dict("records"), start=2):
        try:
            record = model.model_validate(row)
        except ValidationError as exc:
            issue = exc.errors()[0]
            raise ValueError(f"CSV row {row_number}, {issue['loc'][0]}: {issue['msg']}") from exc
        identifier = getattr(record, unique_key)
        if identifier in identifiers:
            raise ValueError(f"Duplicate {unique_key}: {identifier}")
        identifiers.add(identifier)
        records.append(record)
    return records


def read_inventory(source):
    return _read(source, Inventory, "sku")


def read_suppliers(source):
    return _read(source, Supplier, "supplier_id")


def read_orders(source):
    return _read(source, Order, "order_id")


def load_samples():
    return (read_orders(DATA_DIR / "orders.csv"), read_inventory(DATA_DIR / "inventory.csv"),
            read_suppliers(DATA_DIR / "suppliers.csv"))
