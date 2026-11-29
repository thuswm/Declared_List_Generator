"""Age check of the item database file.

The item database is an export that must be refreshed regularly. Its age is
the file's last-modified time; a file older than the configured limit gives
a warning (the tool keeps working: the user may have no newer copy at hand).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

#: Display format of the database date, independent of the browser language.
DATE_FORMAT = "%Y-%m-%d %H:%M"


def file_modified(path: Path) -> datetime | None:
    """Return a file's last-modified time in local time.

    Args:
        path: The file.

    Returns:
        The time (naive, local), or None if the file cannot be read.
    """
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def stale_warning(modified: datetime | None, max_days: int, now: datetime | None = None) -> str:
    """Describe an item database that is older than allowed.

    Args:
        modified: The database file's last-modified time (local); None if unknown.
        max_days: Allowed age in days; 0 turns the check off.
        now: Current local time (injectable for tests).

    Returns:
        The warning, or '' if the file is recent enough, the check is off or
        the date is unknown.
    """
    if not max_days or modified is None:
        return ""
    age = (now or datetime.now()) - modified
    if age.total_seconds() <= max_days * 86400:
        return ""
    days = age.days  # whole days, so "4 days ago" means at least 4 full days
    return (
        f"Item database last updated {modified.strftime(DATE_FORMAT)}, {days} day{'s' if days != 1 else ''} ago "
        f"(limit {max_days} day{'s' if max_days != 1 else ''}): please update it."
    )
