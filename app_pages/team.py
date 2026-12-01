"""Team & access — admins add people and assign roles; audit trail (Milestone 9)."""

import json

import streamlit as st

from core.access import PERMISSION_DESCRIPTIONS, PERMISSIONS, ROLE_RANK, current_actor
from core.enums import MemberRole
from core.exceptions import ResearchRoomError
from services import user_service
from ui.components import empty_state
from ui.guards import load, require_database
from ui.layout import page_header, section_heading
from ui.status import label_for

page_header("Team & access", "Add people, assign roles and review the audit trail.", eyebrow="System")
require_database()
actor = current_actor()
if not actor.can("users.manage"):
    st.error("Only admins and owners can manage access.")
    st.stop()

ROLES = [r.value for r in MemberRole]
assignable = ROLES if actor.role == MemberRole.OWNER.value else [r for r in ROLES if r not in ("owner", "admin")]

with st.expander("What each role can do"):
    rows = []
    for role in sorted(ROLES, key=lambda r: ROLE_RANK[r]):
        allowed = [PERMISSION_DESCRIPTIONS[p] for p, need in PERMISSIONS.items() if ROLE_RANK[role] >= ROLE_RANK[need]]
        rows.append({"Role": label_for(MemberRole, role), "Can": "; ".join(allowed) or "read everything (read-only)"})
    st.table(rows)
    st.caption("Everyone with access can read the workspace. Roles are enforced by the application, "
               "not only hidden in the interface. Only owners can manage owners and admins.")

section_heading("Add a person")
with st.form("add_user", border=False, clear_on_submit=True):
    c1, c2, c3 = st.columns([3, 3, 2])
    email = c1.text_input("Email *", placeholder="name@company.com")
    name = c2.text_input("Name")
    role = c3.selectbox("Role", assignable, index=assignable.index("viewer"),
                        format_func=lambda v: label_for(MemberRole, v))
    if st.form_submit_button("Add person", type="primary"):
        try:
            user_service.add_user(email, name, MemberRole(role))
            st.toast(f"Added {email} as {role}")
            st.rerun()
        except ResearchRoomError as exc:
            st.error(getattr(exc, "user_message", str(exc)))
st.caption("They can sign in with this email once real sign-in is enabled (AUTH_MODE=oidc).")

section_heading("People")
users = load(user_service.list_users)
for u in users:
    c1, c2, c3, c4 = st.columns([4, 2, 2, 1], vertical_alignment="center")
    you = " (you)" if u.id == actor.user_id else ""
    c1.markdown(f"**{u.display_name}**{you}  \n{u.email}"
                + ("" if u.is_active else "  \n_deactivated_")
                + (f"  \nLast sign-in {u.last_login_at:%d %b %Y %H:%M}" if u.last_login_at else ""))
    options = ROLES if actor.role == MemberRole.OWNER.value else (
        assignable if u.role in assignable else [u.role])
    new_role = c2.selectbox("Role", options, index=options.index(u.role), key=f"role_{u.id}",
                            label_visibility="collapsed", format_func=lambda v: label_for(MemberRole, v),
                            disabled=len(options) == 1)
    if new_role != u.role and c3.button("Save role", key=f"save_role_{u.id}"):
        try:
            user_service.change_role(u.id, MemberRole(new_role))
            st.rerun()
        except ResearchRoomError as exc:
            st.error(getattr(exc, "user_message", str(exc)))
    label = "Deactivate" if u.is_active else "Reactivate"
    if c4.button(label, key=f"active_{u.id}", disabled=u.id == actor.user_id):
        try:
            user_service.set_active(u.id, not u.is_active)
            st.rerun()
        except ResearchRoomError as exc:
            st.error(getattr(exc, "user_message", str(exc)))

if actor.can("audit.view"):
    st.write("")
    section_heading("Audit trail")
    f1, f2 = st.columns(2)
    prefixes = {"": "All actions", "user.": "Access", "research_": "Research & plans", "source.": "Sources",
                "evidence.": "Evidence", "claim.": "Claims", "document.": "Documents", "dossier.": "Dossiers",
                "idea.": "Ideas", "project.": "Projects"}
    prefix = f1.selectbox("Show", list(prefixes), format_func=lambda v: prefixes[v], key="audit_prefix")
    people = {None: "Everyone", **{u.id: u.display_name for u in users}}
    who = f2.selectbox("By", list(people), format_func=lambda v: people[v], key="audit_actor")
    entries = load(user_service.audit_entries, 300, prefix or None, who)
    if not entries:
        empty_state("No matching entries", "Actions appear here as people work.")
    else:
        st.dataframe([{"Time (UTC)": e.created_at.strftime("%Y-%m-%d %H:%M:%S"), "By": e.actor,
                       "Action": e.action, "Record": f"{e.entity_type} {e.entity_id or ''}".strip(),
                       "Details": json.dumps(e.details, ensure_ascii=False)[:300]} for e in entries],
                     hide_index=True, width="stretch")
