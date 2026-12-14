"""The same constraint checks serve direct validation and generated lineups."""

from collections import Counter

from app.domain.models import Combo, Part, Ruleset, normalize


def unsupported_part(part: Part, rules: Ruleset) -> str | None:
    if part.configuration != "conventional" or part.kind not in {"blade", "ratchet", "bit"}:
        return f"{part.name}: {part.configuration} configurations are unsupported."
    if rules.requires_catalog and not part.catalog_available:
        return f"{part.name}: an available WBO catalog match is required."
    return None


def part_error(part: Part, rules: Ruleset) -> str | None:
    name = normalize(part.catalog_name or part.name)
    if f"{part.kind}:{name}" in rules.banned_parts:
        return f"{part.name} is banned under the base rules."
    return unsupported_part(part, rules)


def combo_errors(combo: Combo, rules: Ruleset) -> list[str]:
    errors = []
    for part, expected in zip(combo.parts, ("blade", "ratchet", "bit"), strict=True):
        if part.kind != expected:
            errors.append(f"Expected {expected}, received {part.kind}.")
        if error := part_error(part, rules):
            errors.append(error)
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
        errors.extend(combo_errors(combo, rules))
        for part in combo.parts:
            used[part.id] += 1
            identities[part.identity] += 1
    if any(n > 1 for n in identities.values()):
        errors.append("This profile forbids repeating a blade, ratchet, or bit across the lineup.")
    if any(n > inventory.get(part_id, 0) for part_id, n in used.items()):
        errors.append("The lineup uses more parts than the inventory contains.")
    return errors


def supported_inventory(
    parts: list[Part], quantities: dict[int, int], rules: Ruleset
) -> tuple[list[Part], list[str]]:
    usable, warnings = [], []
    for part in parts:
        if quantities.get(part.id, 0) <= 0:
            continue
        if error := part_error(part, rules):
            warnings.append(error)
        else:
            usable.append(part)
    return usable, warnings
