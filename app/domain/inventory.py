"""Read inventory CSVs without interpreting editorial notes as evidence."""

import csv
import io

from pydantic import BaseModel, Field

from app.domain.models import normalize


class InventoryRow(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str
    quantity: int = Field(ge=0, le=99)
    configuration: str = "conventional"


def read_inventory(text: str) -> list[InventoryRow]:
    if len(text) > 100_000:
        raise ValueError("Inventory file is too large (maximum 100 KB).")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames or not {"Item", "Type", "Qty"}.issubset(reader.fieldnames):
        raise ValueError("CSV needs Item, Type, and Qty columns.")
    result = []
    seen = set()
    for number, row in enumerate(reader, start=2):
        if len(result) >= 300:
            raise ValueError("Inventory supports at most 300 rows.")
        name = (row.get("Item") or "").strip()
        category = (row.get("Type") or "").strip().casefold()
        typed = normalize(category.split("(")[0])
        kind = {
            "lockchip": "lockChip",
            "overblade": "overBlade",
            "assistblade": "assistBlade",
            "mainblade": "blade",
            "metalblade": "blade",
        }.get(typed)
        kind = kind or next(
            (k for k in ("blade", "ratchet", "bit") if category.startswith(k)), None
        )
        if kind is None:
            raise ValueError(
                f"Row {number}: unsupported part type; use Blade, Ratchet, Bit, "
                "Lock Chip, Main Blade, Metal Blade, Over Blade or Assist Blade."
            )
        configuration = "conventional"
        if kind in {"lockChip", "overBlade", "assistBlade"} or typed in {"mainblade", "metalblade"}:
            configuration = "modular"
        elif "built-in" in category or "combined" in category:
            configuration = "combined" if kind == "bit" else "integrated"
        try:
            quantity = int(row.get("Qty") or "")
            entry = InventoryRow(
                name=name,
                kind=kind,
                quantity=quantity,
                configuration=configuration,
            )
        except ValueError as exc:
            raise ValueError(
                f"Row {number}: use a part name and an integer quantity from 0–99."
            ) from exc
        identity = kind, normalize(name)
        if not identity[1] or identity in seen:
            raise ValueError(f"Row {number}: blank or duplicate part name within its category.")
        seen.add(identity)
        result.append(entry)
    if not result:
        raise ValueError("Inventory has no part rows.")
    return result
