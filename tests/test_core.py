import pytest
from backend import core

@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB", tmp_path / "t.db"); core.init()

def make(email="a@b.co"):
    core.signup("A", email, "password1"); return core.user_for(core.login(email, "password1", False))

def test_login_and_roles():
    u = make()
    assert u["role"] == "student"
    with pytest.raises(core.Problem): core.login("a@b.co", "wrongpass", False)
    with pytest.raises(core.Problem): core.user_for(core.login("a@b.co", "password1", False), admin=True)

def test_chats_are_private():
    a, b = make(), make("c@d.co")
    cid, _, _ = core.start_turn(a["id"], None, "hello")
    with pytest.raises(core.Problem): core.start_turn(b["id"], cid, "hi")

def test_regenerate_replaces_answer():
    u = make(); cid, q, _ = core.start_turn(u["id"], None, "syllabus")
    core.save_answer(cid, "one")
    _, q2, history = core.start_turn(u["id"], cid, "", True)
    assert q2 == q and history == []

def test_bad_link_rejected():
    with pytest.raises(core.Problem): core.save_item({"title": "x", "link": "javascript:alert(1)"})

def test_deleting_entry_removes_upload(tmp_path):
    up, docs = tmp_path / "up", tmp_path / "docs"; up.mkdir()
    name = "0123456789abcdef.txt"; (up / name).write_text("secret")
    core.save_item({"title": "Doc", "link": "/uploads/" + name}); core.sync_files(up, docs)
    assert (docs / name).exists()
    iid = core.rows("SELECT id FROM items WHERE title='Doc'")[0]["id"]
    core.delete_item(iid, up, docs)
    assert not (docs / name).exists() and not (up / name).exists()
