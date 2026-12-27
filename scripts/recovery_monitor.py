"""Local alert delivery. Inputs are numeric provider fixture readings, never raw logs."""

from datetime import timedelta
from enum import StrEnum


class Alert(StrEnum):
    HEALTH = "health_failed"
    USAGE = "pause_expansion"
    BACKUP = "backup_overdue"


def monitor(deliver, *, status, usage, backup_age):
    if status != 200:
        deliver(Alert.HEALTH)
    if any(used * 5 >= limit * 4 for used, limit in usage):
        deliver(Alert.USAGE)
    if backup_age is None or backup_age >= timedelta(hours=24):
        deliver(Alert.BACKUP)
