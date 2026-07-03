"""End-to-end tests for auth + the product module's standard CRUD surface."""

import pytest


async def _register(client, prefix, email, password="secret1", name=None):
    r = await client.post(
        f"{prefix}/auth/register", json={"email": email, "password": password, "name": name}
    )
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_auth_flow(client, prefix):
    tok = await _register(client, prefix, "u1@x.com")
    assert tok

    # duplicate email rejected
    r = await client.post(f"{prefix}/auth/register", json={"email": "u1@x.com", "password": "secret1"})
    assert r.status_code == 400

    # login works
    r = await client.post(f"{prefix}/auth/login", json={"email": "u1@x.com", "password": "secret1"})
    assert r.status_code == 200 and r.json()["data"]["token"]

    # wrong password rejected
    r = await client.post(f"{prefix}/auth/login", json={"email": "u1@x.com", "password": "nope"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_requires_auth(client, prefix):
    r = await client.get(f"{prefix}/products/list")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_crud_and_loose_fields(client, prefix):
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)

    # create with a loose (undeclared) field
    r = await client.post(f"{prefix}/products/create", headers=h, json={"name": "Alpha", "status": 1, "note": "loose"})
    assert r.status_code == 201                # create returns 201 (parity)
    data = r.json()["data"]
    assert data["name"] == "Alpha"
    assert data["note"] == "loose"           # loose field flattened back out
    assert data["account_id"]                 # ownership set from requester
    sid = data["id"]

    # validation error
    r = await client.post(f"{prefix}/products/create", headers=h, json={"status": 1})
    assert r.status_code == 422

    # view
    r = await client.get(f"{prefix}/products/view/{sid}", headers=h)
    assert r.status_code == 200 and r.json()["data"]["id"] == sid

    # update
    r = await client.put(f"{prefix}/products/update/{sid}", headers=h, json={"name": "Alpha2"})
    assert r.status_code == 200 and r.json()["data"]["name"] == "Alpha2"

    # custom status endpoint
    r = await client.patch(f"{prefix}/products/status/{sid}", headers=h, json={"status": 0})
    assert r.status_code == 200 and r.json()["data"]["status"] == 0
    assert "deactivated" in r.json()["message"]


@pytest.mark.asyncio
async def test_list_search_sort_filter_pagination(client, prefix):
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    await client.post(f"{prefix}/products/create", headers=h, json={"name": "Alpha", "status": 1})
    await client.post(f"{prefix}/products/create", headers=h, json={"name": "Beta", "status": 2})

    r = await client.get(f"{prefix}/products/list", headers=h)
    body = r.json()
    assert len(body["data"]) == 2
    assert "pagination" in body["meta"]

    r = await client.get(f"{prefix}/products/list?search=alph", headers=h)
    assert [d["name"] for d in r.json()["data"]] == ["Alpha"]

    r = await client.get(f"{prefix}/products/list", headers=h, params={"filter": '{"status": 2}'})
    assert [d["name"] for d in r.json()["data"]] == ["Beta"]

    r = await client.get(f"{prefix}/products/list?sort=name&sort_order=asc", headers=h)
    assert [d["name"] for d in r.json()["data"]] == ["Alpha", "Beta"]


@pytest.mark.asyncio
async def test_soft_delete_restore_destroy(client, prefix):
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    sid = (await client.post(f"{prefix}/products/create", headers=h, json={"name": "X", "status": 1})).json()["data"]["id"]

    r = await client.delete(f"{prefix}/products/delete/{sid}", headers=h)
    assert r.status_code == 200 and r.json()["data"]["deleted_at"] is not None
    assert (await client.get(f"{prefix}/products/view/{sid}", headers=h)).status_code == 404

    r = await client.put(f"{prefix}/products/restore/{sid}", headers=h)
    assert r.status_code == 200 and r.json()["data"]["deleted_at"] is None

    assert (await client.delete(f"{prefix}/products/destroy/{sid}", headers=h)).status_code == 200
    assert (await client.get(f"{prefix}/products/view/{sid}", headers=h)).status_code == 404


@pytest.mark.asyncio
async def test_update_null_removes_loose_key(client, prefix):
    """A null value for a loose JSONB field removes the key entirely (JSON
    Merge Patch); other loose fields and real columns are unaffected."""
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    sid = (
        await client.post(
            f"{prefix}/products/create",
            headers=h,
            json={"name": "X", "status": 1, "brand": "Acme", "discount_pct": 15},
        )
    ).json()["data"]["id"]

    r = await client.put(
        f"{prefix}/products/update/{sid}", headers=h, json={"discount_pct": None, "brand": "Beta"}
    )
    d = r.json()["data"]
    assert "discount_pct" not in d           # key removed, not stored as null
    assert d["brand"] == "Beta"              # other loose field updated

    # confirmed on a fresh read
    d = (await client.get(f"{prefix}/products/view/{sid}", headers=h)).json()["data"]
    assert "discount_pct" not in d


@pytest.mark.asyncio
async def test_scope_isolation_and_admin(client, prefix):
    from sqlalchemy import update

    from app.db.session import session_scope
    from app.models.account import Account

    tok1 = await _register(client, prefix, "u1@x.com")
    tok2 = await _register(client, prefix, "u2@x.com")
    h1, h2 = _auth(tok1), _auth(tok2)

    sid = (await client.post(f"{prefix}/products/create", headers=h1, json={"name": "Owned", "status": 1})).json()["data"]["id"]

    # user2 cannot see user1's record
    assert (await client.get(f"{prefix}/products/view/{sid}", headers=h2)).status_code == 404
    assert len((await client.get(f"{prefix}/products/list", headers=h2)).json()["data"]) == 0

    # promote user2 to admin -> sees everything
    async with session_scope() as s:
        await s.execute(update(Account).where(Account.email == "u2@x.com").values(role="admin"))
    assert len((await client.get(f"{prefix}/products/list", headers=h2)).json()["data"]) == 1


@pytest.mark.asyncio
async def test_partial_update_skips_absent_required_fields(client, prefix):
    """Regression: updating only `status` must not fail because required `name`
    is absent from the body (original used skipMissingProperties for partial)."""
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    sid = (await client.post(f"{prefix}/products/create", headers=h, json={"name": "Orig", "status": 1})).json()["data"]["id"]

    r = await client.put(f"{prefix}/products/update/{sid}", headers=h, json={"status": 2})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["status"] == 2
    assert r.json()["data"]["name"] == "Orig"   # untouched, not overwritten by default


@pytest.mark.asyncio
async def test_status_invalid_payload_returns_422(client, prefix):
    """Regression: an out-of-enum status must yield 422, not 500."""
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    sid = (await client.post(f"{prefix}/products/create", headers=h, json={"name": "X", "status": 1})).json()["data"]["id"]

    r = await client.patch(f"{prefix}/products/status/{sid}", headers=h, json={"status": 99})
    assert r.status_code == 422, r.text
    assert r.json()["success"] is False


@pytest.mark.asyncio
async def test_strings_are_deep_trimmed(client, prefix):
    """Regression: declared, loose, and nested string values are all trimmed."""
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    r = await client.post(
        f"{prefix}/products/create",
        headers=h,
        json={"name": "  Padded  ", "status": 1, "vendor": "  Acme  ", "meta": {"note": "  x  "}},
    )
    assert r.status_code == 201
    d = r.json()["data"]
    assert d["name"] == "Padded"          # declared field trimmed
    assert d["vendor"] == "Acme"          # loose top-level field trimmed
    assert d["meta"]["note"] == "x"       # nested string trimmed


@pytest.mark.asyncio
async def test_loose_field_typed_filter_and_sort(client, prefix):
    """Regression: filter/sort on loose JSONB fields respects value type."""
    tok = await _register(client, prefix, "u1@x.com")
    h = _auth(tok)
    await client.post(f"{prefix}/products/create", headers=h, json={"name": "A", "status": 1, "tier": 5, "vip": True})
    await client.post(f"{prefix}/products/create", headers=h, json={"name": "B", "status": 1, "tier": 9, "vip": False})

    r = await client.get(f"{prefix}/products/list", headers=h, params={"filter": '{"tier": 5}'})
    assert [d["name"] for d in r.json()["data"]] == ["A"]

    r = await client.get(f"{prefix}/products/list", headers=h, params={"filter": '{"vip": true}'})
    assert [d["name"] for d in r.json()["data"]] == ["A"]

    r = await client.get(f"{prefix}/products/list?sort=tier&sort_order=desc", headers=h)
    assert [d["name"] for d in r.json()["data"]] == ["B", "A"]


@pytest.mark.asyncio
async def test_system_routes(client, prefix):
    r = await client.get(f"{prefix}/system/ready")
    assert r.status_code == 200 and r.json()["data"]["status"] is True
    r = await client.get(f"{prefix}/system/health")
    assert r.status_code == 200 and r.json()["data"]["is_healthy_db"] is True
