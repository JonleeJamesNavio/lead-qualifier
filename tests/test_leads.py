import pytest

HEADERS = {"X-API-Key": "test-key"}


def make_lead(name="Test", email="test@example.com", monthly_bill=5000, **extra):
    return {"name": name, "email": email, "monthly_bill": monthly_bill, **extra}


def post_leads(client, leads):
    return client.post("/leads/qualify", json=leads, headers=HEADERS)


def test_health_is_open(client):
    assert client.get("/health").status_code == 200


def test_qualify_requires_api_key(client):
    response = client.post("/leads/qualify", json=[make_lead()])
    assert response.status_code == 401


def test_wrong_api_key_rejected(client):
    response = client.post(
        "/leads/qualify", json=[make_lead()], headers={"X-API-Key": "wrong"}
    )
    assert response.status_code == 401


def test_list_requires_api_key(client):
    assert client.get("/leads").status_code == 401


@pytest.mark.parametrize(
    "email, bill, expected",
    [
        ("a@example.com", 3000, "qualified"),
        ("a@example.com", 2999.99, "unqualified"),
        (None, 9000, "unqualified"),
        ("", 9000, "unqualified"),
        ("   ", 9000, "unqualified"),
    ],
)
def test_qualification_rule(client, email, bill, expected):
    response = post_leads(client, [make_lead(email=email, monthly_bill=bill)])
    assert response.status_code == 200
    assert response.json()[0]["status"] == expected


@pytest.mark.parametrize("bad_bill", ["abc", -500])
def test_invalid_bill_rejected(client, bad_bill):
    response = post_leads(client, [make_lead(monthly_bill=bad_bill)])
    assert response.status_code == 422


def test_batch_limit(client):
    leads = [make_lead(email=f"l{i}@example.com") for i in range(101)]
    assert post_leads(client, leads).status_code == 422
    assert post_leads(client, leads[:100]).status_code == 200


def test_empty_batch_rejected(client):
    assert post_leads(client, []).status_code == 422


def test_same_email_updates_instead_of_duplicating(client):
    first = post_leads(
        client,
        [make_lead(name="Ana", email="ana@example.com", monthly_bill=3000)],
    ).json()[0]
    second = post_leads(
        client,
        [make_lead(name="Ana R.", email="  ANA@Example.com ", monthly_bill=1500)],
    ).json()[0]

    assert second["id"] == first["id"]
    assert second["status"] == "unqualified"

    rows = client.get("/leads", headers=HEADERS).json()
    assert len(rows) == 1
    assert rows[0]["name"] == "Ana R."


def test_duplicate_inside_one_batch(client):
    batch = [
        make_lead(name="First", email="x@example.com"),
        make_lead(name="Second", email="X@example.com"),
    ]
    assert post_leads(client, batch).status_code == 200
    assert len(client.get("/leads", headers=HEADERS).json()) == 1


def test_filter_by_status(client):
    batch = [
        make_lead(name="Ana", email="ana@example.com", monthly_bill=3000),
        make_lead(name="Cara", email="cara@example.com", monthly_bill=2999),
    ]
    post_leads(client, batch)

    response = client.get("/leads?status=qualified", headers=HEADERS)
    assert [row["name"] for row in response.json()] == ["Ana"]


def test_invalid_status_rejected(client):
    response = client.get("/leads?status=maybe", headers=HEADERS)
    assert response.status_code == 422


def test_source_defaults_to_api_and_can_be_set(client):
    rows = post_leads(
        client,
        [
            make_lead(name="A", email="a@example.com"),
            make_lead(name="B", email="b@example.com", source=" N8N "),
        ],
    ).json()
    assert [row["source"] for row in rows] == ["api", "n8n"]


def test_invalid_source_rejected(client):
    response = post_leads(client, [make_lead(source="bad source!")])
    assert response.status_code == 422


def test_external_id_dedupes_leads_without_email(client):
    first = post_leads(
        client,
        [make_lead(name="Ben", email=None, source="ghl", external_id="c-1")],
    ).json()[0]
    second = post_leads(
        client,
        [make_lead(name="Ben B.", email=None, source="ghl", external_id="c-1")],
    ).json()[0]

    assert second["id"] == first["id"]
    assert second["name"] == "Ben B."
    assert len(client.get("/leads", headers=HEADERS).json()) == 1


def test_same_external_id_in_different_sources_is_separate(client):
    post_leads(
        client,
        [
            make_lead(name="A", email=None, source="ghl", external_id="42"),
            make_lead(name="B", email=None, source="jobber", external_id="42"),
        ],
    )
    assert len(client.get("/leads", headers=HEADERS).json()) == 2


def test_known_email_is_kept_when_update_has_none(client):
    post_leads(
        client,
        [make_lead(email="ana@example.com", source="ghl", external_id="c-9")],
    )
    updated = post_leads(
        client,
        [make_lead(email=None, source="ghl", external_id="c-9")],
    ).json()[0]

    assert updated["email"] == "ana@example.com"
    assert updated["status"] == "qualified"


def test_list_is_ordered_and_paginated(client):
    post_leads(
        client,
        [make_lead(name=f"L{i}", email=f"l{i}@example.com") for i in range(5)],
    )
    page = client.get("/leads?limit=2&offset=1", headers=HEADERS).json()
    assert [row["name"] for row in page] == ["L1", "L2"]


def test_invalid_page_size_rejected(client):
    assert client.get("/leads?limit=0", headers=HEADERS).status_code == 422
    assert client.get("/leads?limit=501", headers=HEADERS).status_code == 422