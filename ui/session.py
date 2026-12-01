"""Establish the signed-in actor for each page run (Milestone 9).

Called by app.py and by the database guard every page uses, so a page can never
run without an identity. Streamlit runs each script in its own thread; the actor
is set in that thread's context.
"""

from __future__ import annotations

import streamlit as st

from config import get_settings
from core.access import Actor, current_actor, set_actor
from core.exceptions import ResearchRoomError
from services import user_service


def _oidc_identity() -> tuple[str | None, str | None]:
    user = getattr(st, "user", None)
    if user is None or not getattr(user, "is_logged_in", False):
        return None, None
    return getattr(user, "email", None), getattr(user, "name", None)


def ensure_actor(*, reset: bool = False) -> Actor | None:
    """Resolve and set the current actor. Renders a sign-in or access message when there is none."""
    if reset:
        set_actor(None)
    actor = current_actor()
    if actor is not None:
        return actor
    settings = get_settings()
    try:
        if settings.auth_mode == "local":
            actor = user_service.resolve_local_actor()
        else:
            email, name = _oidc_identity()
            if email is None:
                _sign_in_screen()
                return None
            actor = user_service.resolve_oidc_actor(email, name)
    except user_service.AccessNotGranted as exc:
        st.error(f"**No access.** {exc.user_message}")
        if settings.auth_mode == "oidc":
            st.button("Sign out", on_click=st.logout)
        return None
    except ResearchRoomError as exc:
        st.error(f"**Could not establish your identity.** {getattr(exc, 'user_message', str(exc))}")
        return None
    set_actor(actor)
    return actor


def _sign_in_screen() -> None:
    st.markdown("### Sign in to Research Room")
    st.caption("Access is granted by a workspace admin. Signing in confirms who you are.")
    import importlib.util

    if importlib.util.find_spec("authlib") is None:  # required by st.login
        st.error("Sign-in is configured (AUTH_MODE=oidc) but the Authlib package is not installed. "
                 "Install it with `pip install Authlib`.")
        return
    st.button("Sign in", type="primary", on_click=st.login)
