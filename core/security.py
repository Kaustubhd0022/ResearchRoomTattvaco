"""Helpers for keeping secrets out of the UI and logs."""

from sqlalchemy.engine import make_url


def mask_database_url(url: str) -> str:
    """Return the URL with any password replaced, safe to display."""
    try:
        return make_url(url).render_as_string(hide_password=True)
    except Exception:  # malformed URL: show nothing sensitive
        return "<unparseable database URL>"
