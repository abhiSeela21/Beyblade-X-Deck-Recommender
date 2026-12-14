"""The same constraint checks serve direct validation and generated lineups."""

from collections import Counter

from app.domain.models import Combo, Part, Ruleset


def combo_errors(combo: Combo) -> list[str]:
    errors = []
    for part, expected in zip(combo.parts, ("blade", "ratchet", "bit"), strict=True):
        if part.kind != expected:
            errors.append(f"Expected {expected}, received {part.kind}.")
        if part.configuration != "conventional":
            errors.append(f"{part.name}: {part.configuration} configurations are unsupported.")
    return errors


def lineup_errors(
    combos: list[Combo], inventory: dict[int, int], rules: Ruleset, *, preview: bool = False
) -> list[str]:
    errors = []
    if not rules.verified and not preview:
        errors.append("Ruleset verification is pending; no legality result is available.")
    if len(combos) != 3:
        errors.append("A lineup must contain exactly three Beys.")
    used: Counter[int] = Counter()
    identities: Counter[str] = Counter()
    for combo in combos:
        errors.extend(combo_errors(combo))
        for part in combo.parts:
            used[part.id] += 1
            identities[part.identity] += 1
    if any(n > 1 for n in identities.values()):
        errors.append("This profile forbids repeating a blade, ratchet, or bit across the lineup.")
    if any(n > inventory.get(part_id, 0) for part_id, n in used.items()):
        errors.append("The lineup uses more parts than the inventory contains.")
    return errors


def supported_inventory(
    parts: list[Part], quantities: dict[int, int]
) -> tuple[list[Part], list[str]]:
    usable, warnings = [], []
    for part in parts:
        if quantities.get(part.id, 0) <= 0:
            continue
        if part.configuration != "conventional" or part.kind not in {"blade", "ratchet", "bit"}:
            warnings.append(f"{part.name} was excluded: {part.configuration} is unsupported.")
        else:
            usable.append(part)
    return usable, warnings
