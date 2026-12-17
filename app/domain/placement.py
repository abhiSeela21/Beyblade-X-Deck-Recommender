"""Experimental podium association, not a win-rate estimate."""


def podium_support(rows):
    """Cap repeated player/stage reports at the best placing per combo-event.

    Callers provide training rows only. Rows from mixed or unverified finals
    must have verified_finals=False; first-stage-only usage never contributes.
    """
    weights = {}
    for row in rows:
        if not row["verified_finals"] or not row["finals"]:
            continue
        placement = row["placement"]
        if type(placement) is not int or placement not in (1, 2, 3):
            raise ValueError("Podium scoring requires an observed placing from 1 to 3.")
        key = tuple(row["key"]), row["event_id"]
        weights[key] = max(weights.get(key, 0), 4 - placement)
    totals = {}
    for (key, _), weight in weights.items():
        totals[key] = totals.get(key, 0) + weight
    return totals
