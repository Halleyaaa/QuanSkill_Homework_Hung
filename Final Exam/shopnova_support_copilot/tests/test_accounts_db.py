"""Accounts, the database copy of the policies, and the sign-in pages.

The database tests also run on SQL Server when SHOPNOVA_TEST_SQLSERVER is set to a server name. They use a separate
database, ShopNovaCopilot_Test, and delete it afterwards."""
import json
import os
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from streamlit.testing.v1 import AppTest

from copilot import accounts as acc
from copilot.accounts import AccountError, Accounts
from copilot.database import SQLSERVER, Database, DatabaseError, sqlite_schema
from copilot.factory import build_service
from copilot.kb_backend import load_policies
from copilot.language import UI
from copilot.schemas import MemoryRecord
from copilot.storage import SQLMemoryStore, differences, import_policies, load_policies_from_db, load_tickets
from setup_db import create_database, setup
from test_language import ROOT, _page

PW = "correct horse"
SERVER = os.environ.get("SHOPNOVA_TEST_SQLSERVER")
ENGINES = ["sqlite", pytest.param("sqlserver", marks=pytest.mark.skipif(not SERVER, reason="SHOPNOVA_TEST_SQLSERVER is not set"))]


@pytest.fixture(scope="module")
def sqlserver_config():
    import pyodbc
    cfg = {**SQLSERVER, "server": SERVER, "database": "ShopNovaCopilot_Test"}
    drop = "IF DB_ID('ShopNovaCopilot_Test') IS NOT NULL BEGIN ALTER DATABASE ShopNovaCopilot_Test SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE ShopNovaCopilot_Test END"
    con = pyodbc.connect(f"DRIVER={{{cfg['driver']}}};SERVER={SERVER};DATABASE=master;Trusted_Connection=yes;TrustServerCertificate=yes", autocommit=True)
    con.execute(drop)
    yield cfg
    con.execute(drop)
    con.close()


@pytest.fixture(params=ENGINES)
def db(request, database):
    if request.param == "sqlite":
        return database
    cfg = request.getfixturevalue("sqlserver_config")
    setup(cfg, history=False)                            # also points SHOPNOVA_DB_CONFIG's temporary file at SQL Server
    d = Database(cfg)
    for table in ("Users", "Notes", "UsageEvents"):
        d.run(f"DELETE FROM {table}")
    return d


def _register(db, name="lan.tran", email="lan@example.com"):
    return Accounts(db).register(name, "Trần Thị Lan", email, PW, PW)


def _fails(key, call, *args):
    with pytest.raises(AccountError) as e:
        call(*args)
    assert str(e.value) == key and key in UI


# ------------------------------------------------------------------ accounts
def test_register_and_sign_in_with_username_or_email(db):
    _register(db)
    for name in ("lan.tran", " LAN@example.com "):
        assert Accounts(db).sign_in(name, PW) == {"username": "lan.tran", "full_name": "Trần Thị Lan"}


def test_secrets_are_not_stored_in_readable_form(db):
    code = _register(db)
    row = str(db.query("SELECT * FROM Users"))
    assert PW not in row and code not in row and code.replace("-", "") not in row


def test_duplicate_name_or_email_is_refused(db):
    _register(db)
    _fails("err_taken", _register, db, "LAN.tran", "other@example.com")
    _fails("err_taken", _register, db, "other", "LAN@example.com")


@pytest.mark.parametrize("key,args", [("err_username", ("a b", "A", "a@b.co", PW, PW)), ("err_name", ("abc", " ", "a@b.co", PW, PW)),
                                      ("err_email", ("abc", "A", "nope", PW, PW)), ("err_password", ("abc", "A", "a@b.co", "short", "short")),
                                      ("err_repeat", ("abc", "A", "a@b.co", PW, PW + "x"))])
def test_bad_registration(database, key, args):
    _fails(key, Accounts(database).register, *args)
    assert database.query("SELECT * FROM Users") == []


def test_unknown_user_and_wrong_password_give_the_same_error(db):
    _register(db)
    _fails("err_sign_in", Accounts(db).sign_in, "lan.tran", "wrong password")
    _fails("err_sign_in", Accounts(db).sign_in, "nobody", "wrong password")


def test_quote_characters_are_plain_text(db):
    _register(db)
    _fails("err_sign_in", Accounts(db).sign_in, "' OR 1=1 --", PW)


def test_five_wrong_tries_lock_the_account_for_fifteen_minutes(db, monkeypatch):
    code = _register(db)
    a = Accounts(db)
    for _ in range(5):
        _fails("err_sign_in", a.sign_in, "lan.tran", "wrong password")
    _fails("err_locked", a.sign_in, "lan.tran", PW)
    _fails("err_locked", a.reset_password, "lan.tran", code, PW, PW)
    later = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(minutes=acc.LOCK_MINUTES, seconds=1)
    monkeypatch.setattr(Accounts, "_now", staticmethod(lambda: later))
    assert a.sign_in("lan.tran", PW)["username"] == "lan.tran"


def test_recovery_code_works_once(db):
    code = _register(db)
    a = Accounts(db)
    new_code = a.reset_password("lan.tran", code.lower().replace("-", " "), "another secret", "another secret")
    _fails("err_reset", a.reset_password, "lan.tran", code, PW, PW)
    _fails("err_sign_in", a.sign_in, "lan.tran", PW)
    assert a.sign_in("lan.tran", "another secret") and new_code != code


# ------------------------------------------------------------------ data in the database
def test_policies_in_the_database_equal_the_tested_files(db):
    rows, vi = load_policies_from_db(db)
    assert len(rows) == 20 and differences(rows, load_policies(ROOT / "data/knowledge_articles.jsonl")) == []
    assert vi == json.loads((ROOT / "data/policies_vi.json").read_text(encoding="utf-8"))


def test_answers_from_the_database_equal_answers_from_the_files(db, service):
    from_db = build_service(policies=load_policies_from_db(db)[0], store=SQLMemoryStore(db))
    for question in ("Customer wants to return a sweater", "How long does a card refund take?", "Can the customer pay in instalments?"):
        a, b = from_db.ask(question), service.ask(question)
        assert (a.status, a.answer, a.message, a.checks, a.sources) == (b.status, b.answer, b.message, b.checks, b.sources)


def test_a_failed_import_keeps_the_old_policies(db):
    rows = load_policies(ROOT / "data/knowledge_articles.jsonl")
    with pytest.raises(KeyError):
        with db.transaction() as con:
            import_policies(con, rows, {"titles": {}, "texts": {}, "conditions": {}, "actions": {}})
    assert len(load_policies_from_db(db)[0]) == 20


def test_running_setup_again_keeps_accounts(db):
    _register(db)
    assert setup(db.config, history=False)["Users"] == 1


def test_notes_survive_and_stay_in_their_scope(db):
    store = SQLMemoryStore(db)
    note = store.add(MemoryRecord("preference", "Trả lời bằng gạch đầu dòng", "agent", "lan.tran", source_turn_ids=["t1"]))
    again = SQLMemoryStore(Database(db.config))
    assert again.list_for_scope("agent", "lan.tran") == [note] and again.list_for_scope("agent", "other") == []
    again.update(replace(note, active=False))
    assert again.list_for_scope("agent", "lan.tran") == [] and again.get(note.memory_id).active is False
    assert again.delete(note.memory_id) and not again.delete(note.memory_id)


def test_tickets(db):
    assert load_tickets(db) == json.loads((ROOT / "configs/app_config.json").read_text(encoding="utf-8"))["tickets"]


def test_sqlite_schema_has_no_sql_server_words():
    assert not any(w in sqlite_schema() for w in ("dbo", "OBJECT_ID", "IDENTITY", "DATETIME2", "INDEX"))


@pytest.mark.parametrize("name", ["master", "x]; DROP DATABASE y", ""])
def test_setup_refuses_a_dangerous_database_name(name):
    with pytest.raises(DatabaseError):
        create_database({**SQLSERVER, "database": name})


# ------------------------------------------------------------------ pages
def _submit(at, label, **values):
    for k, v in values.items():
        at.text_input(key=f"auth_{k}").set_value(v)
    next(b for b in at.button if b.label == label and b.key not in {"to_register", "to_forgot", "to_sign_in"}).click().run()
    assert not at.exception
    return at


def test_app_is_closed_without_sign_in():
    at = _page(user=None)
    assert at.header[0].value == "Sign in" and not at.text_area and not at.selectbox


def test_register_then_sign_out_then_sign_in():
    at = _page(user=None)
    at.button(key="to_register").click().run()
    _submit(at, "Create account", full_name="Lan", username="lan", email="lan@example.com", new_password=PW, repeat=PW)
    assert at.header[0].value == "Save your recovery code" and at.button(key="code_continue").disabled and not at.text_area
    at.checkbox(key="code_saved").check().run()
    at.button(key="code_continue").click().run()
    assert at.text_area(key="question_box") is not None and at.sidebar.text[0].value == "Lan"
    at.button(key="ex_30").click().run()
    at.button(key="sign_out").click().run()
    assert "details" not in at.session_state and at.header[0].value == "Sign in"
    _submit(at, "Sign in", login="lan", password="wrong password")
    assert at.error[0].value == "Wrong username or password."
    _submit(at, "Sign in", login="lan", password=PW)
    assert at.text_area(key="question_box") is not None and not at.success


def test_forgot_password_page_in_vietnamese(database):
    code = _register(database)
    at = _page("vi", user=None)
    at.button(key="to_forgot").click().run()
    _submit(at, "Đặt mật khẩu mới", login="lan.tran", code=code, new_password="another secret", repeat="another secret")
    assert at.header[0].value == "Lưu mã khôi phục" and at.code[0].value != code


def test_page_warns_when_a_policy_was_edited_in_the_database(database):
    database.run("UPDATE PolicySentences SET text_en = 'Customers can return items within 90 days.' WHERE kb_id = 'KB-001' AND paragraph_no = 1 AND sentence_no = 1")
    assert "KB-001" in _page().sidebar.warning[0].value


def test_missing_database_gives_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOPNOVA_DB_CONFIG", str(tmp_path / "missing.json"))
    at = _page(user=None)
    assert not at.exception and "currently unavailable" in at.error[0].value and not at.text_input


def test_empty_sign_in_asks_for_the_fields():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    next(b for b in at.button if b.label == "Sign in").click().run()
    assert at.error[0].value == "Please fill in every field."


def test_light_dark_switch_is_on_every_page_and_has_its_menu():
    """The switch presses Streamlit's own theme menu, which exists only with two themes and outside "minimal" mode."""
    import tomllib
    cfg = tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))
    assert cfg["client"]["toolbarMode"] != "minimal" and cfg["theme"]["light"] and cfg["theme"]["dark"]
    for lang, label in (("en", "Dark mode"), ("vi", "Nền tối")):
        at = _page(lang, user=None)
        assert not at.exception and [json.loads(e.proto.json) for e in at.main if e.type == "bidi_component"] == [{"label": label}]
