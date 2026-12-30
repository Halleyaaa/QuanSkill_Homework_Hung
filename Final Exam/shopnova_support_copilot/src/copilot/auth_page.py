"""The pages before the app: sign in, create an account, forgot password, and the recovery code that is shown once."""
from __future__ import annotations

import streamlit as st

from .accounts import AccountError, Accounts


def _go(view: str) -> None:
    st.session_state.auth_view = view


def _enter(user: dict) -> None:
    st.session_state.user = user
    for key in ("auth_view", "new_code"):
        st.session_state.pop(key, None)


def _recovery_code(t) -> None:
    """Shown after registering and after a reset. The code is not stored in readable form, so this is the only chance."""
    new = st.session_state.new_code
    st.header(t("code_title"))
    st.success(t(new["message"]))
    st.markdown(t("code_help"))
    st.code(new["code"], language=None)
    saved = st.checkbox(t("code_saved"), key="code_saved")
    st.button(t("continue"), type="primary", disabled=not saved, key="code_continue", on_click=_enter, args=(new["user"],), width="stretch")


def _fields(t, *names) -> dict:
    kinds = {"password": {"type": "password", "autocomplete": "current-password"},
             "new_password": {"type": "password", "autocomplete": "new-password"},
             "repeat": {"type": "password", "autocomplete": "new-password"},
             "username": {"autocomplete": "username", "max_chars": 30}, "login": {"autocomplete": "username", "max_chars": 254},
             "email": {"autocomplete": "email", "max_chars": 254},
             "full_name": {"autocomplete": "name", "max_chars": 80}, "code": {"autocomplete": "off", "max_chars": 40, "placeholder": "XXXX-XXXX-XXXX-XXXX"}}
    helps = {"username": "help_username", "email": "help_email", "new_password": "help_password", "code": "help_code"}
    return {n: st.text_input(t(f"f_{n}"), key=f"auth_{n}", help=t(helps[n]) if n in helps else None, **kinds[n]) for n in names}


def show(t, accounts: Accounts) -> None:
    if "new_code" in st.session_state:
        return _recovery_code(t)
    view = st.session_state.get("auth_view", "sign_in")
    st.header(t(f"{view}_title"))
    fields = {"sign_in": ("login", "password"), "register": ("full_name", "username", "email", "new_password", "repeat"),
              "forgot": ("login", "code", "new_password", "repeat")}[view]
    if view == "forgot":
        st.markdown(t("forgot_help"))
    with st.form(f"{view}_form"):
        v = _fields(t, *fields)
        submitted = st.form_submit_button(t(f"{view}_button"), type="primary", width="stretch")
    if submitted and not all(value.strip() for value in v.values()):
        st.error(t("err_empty"))
    elif submitted:
        try:
            if view == "sign_in":
                _enter(accounts.sign_in(v["login"], v["password"]))
            elif view == "register":
                code = accounts.register(v["username"], v["full_name"], v["email"], v["new_password"], v["repeat"])
                st.session_state.new_code = {"code": code, "message": "registered", "user": accounts.sign_in(v["username"], v["new_password"])}
            else:
                code = accounts.reset_password(v["login"], v["code"], v["new_password"], v["repeat"])
                st.session_state.new_code = {"code": code, "message": "was_reset", "user": accounts.sign_in(v["login"], v["new_password"])}
        except AccountError as exc:
            st.error(t(str(exc)))
        else:
            st.rerun()
    if view == "sign_in":
        st.button(t("to_forgot"), key="to_forgot", on_click=_go, args=("forgot",), type="tertiary")         # looks like a link
        st.button(t("to_register"), key="to_register", on_click=_go, args=("register",), width="stretch")
    else:
        st.button(t("to_sign_in"), key="to_sign_in", on_click=_go, args=("sign_in",), width="stretch")
