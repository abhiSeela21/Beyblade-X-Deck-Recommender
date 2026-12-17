"""Experimental exact/core incidence scores; input must contain training events only."""

from fractions import Fraction

from app.domain.models import Combo, Evidence


def core_scorers(training: Evidence, *, k: int = 3):
    """Return scores over distinct exact-combo/event entries.

    Each event contributes once per exact build, regardless of repeated rows,
    placements or stages. Marginals sum those entries. These are report
    frequencies, not player-level podium rates or estimates of winning.
    """
    if type(k) is not int or k <= 0:
        raise ValueError("Blend k must be a positive integer.")
    exact = {
        key: {row["event_id"] for row in rows}
        for key, rows in training.eligible.items()
    }
    cores, ratchets = {}, {}
    for (blade, _, bit), events in exact.items():
        cores[(blade, bit)] = cores.get((blade, bit), 0) + len(events)
    for (_, ratchet, _), events in exact.items():
        ratchets[ratchet] = ratchets.get(ratchet, 0) + len(events)
    denominator = sum(map(len, exact.values()))

    def core(combo: Combo):
        n_core = cores.get((combo.blade.id, combo.bit.id), 0)
        return Fraction(n_core, denominator or 1), 0

    def blended(combo: Combo):
        n = len(exact.get(combo.key, set()))
        exact_score = Fraction(n, denominator or 1)
        weight = Fraction(n, n + k)
        prior = core(combo)[0] * Fraction(ratchets.get(combo.ratchet.id, 0), denominator or 1)
        return weight * exact_score + (1 - weight) * prior, 0

    return {"blade_bit": core, "adaptive_blend": blended}
