import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["SECRET_KEY"] = "test-only-secret-key-not-for-production"
os.environ["DATABASE_URL"] = "sqlite://"

from Security.main1 import (  # noqa: E402
    Base,
    UserRecord,
    app,
    get_db,
    get_password_hash,
)


@pytest.fixture
def test_session_local() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    try:
        yield test_session_local
    finally:
        engine.dispose()


@pytest.fixture
def client(
    test_session_local: sessionmaker[Session],
) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with test_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def create_account(
    test_session_local: sessionmaker[Session],
    username: str,
    role: str,
    password: str,
) -> dict[str, str]:
    with test_session_local() as db:
        account = UserRecord(
            username=username,
            email=f"{username}@example.com",
            full_name=username.title(),
            hashed_password=get_password_hash(password),
            role=role,
            disabled=False,
        )
        db.add(account)
        db.commit()
        db.refresh(account)
        return {"id": str(account.id), "username": account.username}


def login(client: TestClient, username: str, password: str) -> dict[str, str]:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def employee_payload(username: str = "employee-one") -> dict:
    return {
        "username": username,
        "company_email": f"{username}@example.com",
        "full_name": "Employee One",
        "temporary_password": "employee-password-long-2026",
        "profile": {
            "job_title": "Engineer",
            "department": "Platform",
            "work_phone": "5550100",
            "start_date": "2024-01-15",
            "manager_user_id": None,
            "work_location": "HQ",
        },
    }


def test_admin_can_create_employee_but_role_cannot_be_forged(
    client: TestClient,
    test_session_local: sessionmaker[Session],
) -> None:
    create_account(
        test_session_local,
        "admin",
        "admin",
        "admin-password-long-2026",
    )
    admin_headers = login(client, "admin", "admin-password-long-2026")

    response = client.post(
        "/admin/employees",
        json=employee_payload(),
        headers=admin_headers,
    )

    assert response.status_code == 201, response.text
    assert response.json()["user"]["role"] == "employee"
    assert "hashed_password" not in response.text

    forged_payload = employee_payload("employee-two")
    forged_payload["role"] = "admin"
    forged = client.post(
        "/admin/employees",
        json=forged_payload,
        headers=admin_headers,
    )
    assert forged.status_code == 422


def test_employee_can_only_access_employee_routes(
    client: TestClient,
    test_session_local: sessionmaker[Session],
) -> None:
    create_account(
        test_session_local,
        "admin",
        "admin",
        "admin-password-long-2026",
    )
    admin_headers = login(client, "admin", "admin-password-long-2026")
    created = client.post(
        "/admin/employees",
        json=employee_payload(),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text

    employee_headers = login(
        client,
        "employee-one",
        "employee-password-long-2026",
    )
    own_profile = client.get("/employees/me", headers=employee_headers)
    assert own_profile.status_code == 200, own_profile.text
    assert own_profile.json()["user"]["username"] == "employee-one"
    assert client.get("/admin/employees", headers=employee_headers).status_code == 403
    assert client.get("/admin/employees").status_code == 401

    skill = client.post(
        "/employees/me/skills",
        json={"name": "Python"},
        headers=employee_headers,
    )
    assert skill.status_code == 201, skill.text
    assert client.get(
        "/employees/me/skills",
        headers=employee_headers,
    ).json() == [{"name": "Python", "id": skill.json()["id"]}]

    education = client.post(
        "/employees/me/education",
        json={
            "institution": "Example University",
            "qualification": "BSc",
            "field_of_study": "Computer Science",
            "start_year": 2018,
            "end_year": 2022,
        },
        headers=employee_headers,
    )
    assert education.status_code == 201, education.text
    assert "hashed_password" not in education.text


def test_ceo_only_receives_aggregate_dashboard(
    client: TestClient,
    test_session_local: sessionmaker[Session],
) -> None:
    create_account(
        test_session_local,
        "admin",
        "admin",
        "admin-password-long-2026",
    )
    admin_headers = login(client, "admin", "admin-password-long-2026")
    client.post(
        "/admin/employees",
        json=employee_payload(),
        headers=admin_headers,
    )
    create_account(
        test_session_local,
        "chief",
        "ceo",
        "ceo-password-long-2026",
    )

    ceo_headers = login(client, "chief", "ceo-password-long-2026")
    dashboard = client.get("/ceo/dashboard", headers=ceo_headers)
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json() == {
        "active_headcount": 1,
        "employees_by_department": [{"department": "Platform", "count": 1}],
    }

    employee_headers = login(
        client,
        "employee-one",
        "employee-password-long-2026",
    )
    assert client.get("/ceo/dashboard", headers=employee_headers).status_code == 403


def test_disabled_employee_loses_access(
    client: TestClient,
    test_session_local: sessionmaker[Session],
) -> None:
    create_account(
        test_session_local,
        "admin",
        "admin",
        "admin-password-long-2026",
    )
    admin_headers = login(client, "admin", "admin-password-long-2026")
    created = client.post(
        "/admin/employees",
        json=employee_payload(),
        headers=admin_headers,
    )
    employee_id = created.json()["user"]["id"]
    employee_headers = login(
        client,
        "employee-one",
        "employee-password-long-2026",
    )

    disabled = client.post(
        f"/admin/employees/{employee_id}/disable",
        headers=admin_headers,
    )
    assert disabled.status_code == 204, disabled.text
    assert client.get("/employees/me", headers=employee_headers).status_code == 403


def test_employee_portal_is_served_without_replacing_swagger(
    client: TestClient,
) -> None:
    portal = client.get("/")
    assert portal.status_code == 200
    assert "Thakur People" in portal.text

    script = client.get("/portal-assets/app.js")
    assert script.status_code == 200
    assert "access_token" in script.text

    favicon = client.get("/portal-assets/favicon.svg")
    assert favicon.status_code == 200

    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "swagger-ui" in docs.text


def test_admin_can_complete_and_update_legacy_employee_profile(
    client: TestClient,
    test_session_local: sessionmaker[Session],
) -> None:
    create_account(
        test_session_local,
        "admin",
        "admin",
        "admin-password-long-2026",
    )
    legacy_employee = create_account(
        test_session_local,
        "legacy-employee",
        "employee",
        "employee-password-long-2026",
    )
    admin_headers = login(client, "admin", "admin-password-long-2026")

    unprofiled = client.get(
        "/admin/accounts/unprofiled",
        headers=admin_headers,
    )
    assert unprofiled.status_code == 200, unprofiled.text
    assert [row["username"] for row in unprofiled.json()] == ["legacy-employee"]

    profile = client.post(
        f"/admin/employees/{legacy_employee['id']}/profile",
        json={
            "job_title": "Analyst",
            "department": "Operations",
            "work_phone": None,
            "start_date": "2022-05-01",
            "manager_user_id": None,
            "work_location": "HQ",
        },
        headers=admin_headers,
    )
    assert profile.status_code == 201, profile.text

    update = client.patch(
        f"/admin/employees/{legacy_employee['id']}",
        json={
            "company_email": "updated-employee@example.com",
            "full_name": "Updated Employee",
            "department": "People Operations",
        },
        headers=admin_headers,
    )
    assert update.status_code == 200, update.text
    assert update.json()["user"]["email"] == "updated-employee@example.com"
    assert update.json()["user"]["full_name"] == "Updated Employee"
    assert update.json()["department"] == "People Operations"
