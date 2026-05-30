from pathlib import Path

import sqlite3

import app as app_module


def _setup_test_database(db_path: Path) -> None:
    schema_path = Path(__file__).resolve().parents[1] / "database" / "schema.sql"
    schema = schema_path.read_text(encoding="utf-8")

    conn = sqlite3.connect(db_path)
    conn.executescript(schema)
    conn.execute(
        """
        INSERT INTO foods (name, calories, protein, carbs, fat, fiber, sugar)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("Banana", 89.0, 1.1, 22.8, 0.3, 2.6, 12.2),
    )
    conn.commit()
    conn.close()


def _register(client, name: str, email: str, password: str = "secret123"):
    return client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
        follow_redirects=True,
    )


def _logout(client):
    return client.get("/logout", follow_redirects=True)


def test_profile_rejects_invalid_age(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.post(
        "/profile",
        data={
            "name": "Rohith",
            "age": 5,
            "gender": "male",
            "weight_kg": 70,
            "height_cm": 170,
            "activity_level": "moderate",
            "goal": "maintain",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Age must be between 10 and 90." in response.data


def test_log_meal_rejects_invalid_meal_type(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.post(
        "/log-meal",
        data={
            "meal_date": "2026-05-28",
            "meal_type": "Brunch",
            "food_id": 1,
            "quantity": 120,
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Invalid meal type selected." in response.data


def test_dashboard_falls_back_on_invalid_date(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.get("/dashboard?date=2026-99-99", follow_redirects=True)

    assert response.status_code == 200
    assert b"Invalid date format. Showing today&#39;s dashboard." in response.data


def test_log_meal_success_path(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.post(
        "/log-meal",
        data={
            "meal_date": "2026-05-28",
            "meal_type": "Lunch",
            "food_id": 1,
            "quantity": 150,
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Meal logged successfully with 1 item(s)." in response.data


def test_log_water_updates_dashboard(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.post(
        "/log-water",
        data={"meal_date": "2026-05-28", "glasses": 6},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Water intake updated." in response.data
    assert b"6 / 8 glasses" in response.data


def test_log_meal_multiple_items_single_submit(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.post(
        "/log-meal",
        data={
            "meal_date": "2026-05-28",
            "meal_type": "Dinner",
            "food_id[]": ["1", "1"],
            "quantity[]": ["150", "50"],
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Meal logged successfully with 2 item(s)." in response.data


def test_protected_routes_redirect_to_login(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()

    response = client.get("/dashboard", follow_redirects=True)

    assert response.status_code == 200
    assert b"Please login to continue." in response.data


def test_users_see_only_their_own_meals(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()

    _register(client, "User One", "one@test.com")
    client.post(
        "/log-meal",
        data={
            "meal_date": "2026-05-28",
            "meal_type": "Lunch",
            "food_id": 1,
            "quantity": 120,
        },
        follow_redirects=True,
    )

    _logout(client)
    _register(client, "User Two", "two@test.com")

    response = client.get("/history", follow_redirects=True)

    assert response.status_code == 200
    assert b"No meal records yet." in response.data


def test_co_showcase_route(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.get("/co-showcase", follow_redirects=True)

    assert response.status_code == 200
    assert b"CO Coverage Showcase" in response.data
    assert b"CO2: Search Algorithms" in response.data


def test_home_shows_co_coverage_meter_for_logged_in_user(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    _setup_test_database(db_path)
    monkeypatch.setattr(app_module, "DATABASE_PATH", str(db_path))

    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    _register(client, "Rohith", "rohith@test.com")

    response = client.get("/", follow_redirects=True)

    assert response.status_code == 200
    assert b"CO Coverage Meter (Live)" in response.data
