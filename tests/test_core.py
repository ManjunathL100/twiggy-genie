import pytest
from app import db, services as s

@pytest.fixture
def uid(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB", tmp_path / "test.db")
    db.seed()
    return s.user_from_token(s.create_user("veg", ["peanut"], "Bengaluru"))

def test_search_is_safe(uid):
    for d in s.search(uid, limit=100):
        assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]

def test_fake_id_fails(uid):
    with pytest.raises(ValueError):
        s.place_order(uid, "made-up")

def test_order_once(uid):
    s.add_to_cart(uid, s.search(uid)[0]["id"])
    cid = s.preview_order(uid)["confirmation_id"]
    assert s.place_order(uid, cid)["status"] == "PLACED"
    with pytest.raises(ValueError):
        s.place_order(uid, cid)
