import pytest

HEADERS = {"X-API-Key": "test-key"}


def make_lead(name="Test", email="test@example.com", monthly_bill=5000):
    return {"name": name, "email": email, "monthly_bill": monthly_bill}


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
    response = client.post(
        "/leads/qualify",
        json=[make_lead(email=email, monthly_bill=bill)],
        headers=HEADERS,
    )
    assert response.status_code == 200
    assert response.json()[0]["status"] == expected


@pytest.mark.parametrize("bad_bill", ["abc", -500])
def test_invalid_bill_rejected(client, bad_bill):
    response = client.post(
        "/leads/qualify", json=[make_lead(monthly_bill=bad_bill)], headers=HEADERS
    )
    assert response.status_code == 422


def test_batch_limit(client):
    leads = [make_lead(email=f"l{i}@example.com") for i in range(101)]
    too_many = client.post("/leads/qualify", json=leads, headers=HEADERS)
    assert too_many.status_code == 422

    allowed = client.post("/leads/qualify", json=leads[:100], headers=HEADERS)
    assert allowed.status_code == 200


def test_empty_batch_rejected(client):
    response = client.post("/leads/qualify", json=[], headers=HEADERS)
    assert response.status_code == 422


def test_same_email_updates_instead_of_duplicating(client):
    first = client.post(
        "/leads/qualify",
        json=[make_lead(name="Ana", email="ana@example.com", monthly_bill=3000)],
        headers=HEADERS,
    ).json()[0]
    second = client.post(
        "/leads/qualify",
        json=[make_lead(name="Ana R.", email="  ANA@Example.com ", monthly_bill=1500)],
        headers=HEADERS,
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
    response = client.post("/leads/qualify", json=batch, headers=HEADERS)
    assert response.status_code == 200
    assert len(client.get("/leads", headers=HEADERS).json()) == 1


def test_filter_by_status(client):
    batch = [
        make_lead(name="Ana", email="ana@example.com", monthly_bill=3000),
        make_lead(name="Cara", email="cara@example.com", monthly_bill=2999),
    ]
    client.post("/leads/qualify", json=batch, headers=HEADERS)

    response = client.get("/leads?status=qualified", headers=HEADERS)
    assert [row["name"] for row in response.json()] == ["Ana"]


def test_invalid_status_rejected(client):
    response = client.get("/leads?status=maybe", headers=HEADERS)
    assert response.status_code == 422