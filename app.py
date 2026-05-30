from __future__ import annotations

from functools import wraps
import os
import sqlite3
from datetime import datetime, timedelta

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from config import DATABASE_PATH, FOODS_CSV_PATH, SECRET_KEY
from database.seed_foods import seed_foods
from services.ai_co import (
    co1_daily_state_summary,
    co2_food_heuristic_score,
    co2_history_efficiency_score,
    co3_validate_meal_bundle,
    co3_history_constraint_quality,
    co4_pick_daily_policy,
    co5_estimate_dehydration_risk,
    generate_co_showcase,
)
from services.nutrition import calculate_daily_targets, summarize_entries
from services.recommendations import generate_recommendations

app = Flask(
    __name__,
    template_folder="html_files",
    static_folder="css_files",
    static_url_path="/css-files",
)
app.config["SECRET_KEY"] = SECRET_KEY


MEAL_TYPES = ["Breakfast", "Lunch", "Dinner", "Snack"]
ALLOWED_GENDERS = {"male", "female"}
ALLOWED_ACTIVITY_LEVELS = {"sedentary", "light", "moderate", "active", "very_active"}
ALLOWED_GOALS = {"lose", "maintain", "gain"}
FOOD_CATEGORY_ORDER = [
    "Indian Staples",
    "Indian Breakfast",
    "Indian Curries and Sides",
    "Indian Snacks and Street Food",
    "Indian Sweets and Drinks",
    "Protein and Dairy",
    "Fruits and Vegetables",
    "Others",
]


def _parse_iso_date(value: str, field_name: str = "Date") -> str:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format.") from exc
    return parsed.isoformat()


def _calculate_streak(meal_dates: set[str], selected_date: str) -> int:
    streak = 0
    current_day = datetime.strptime(selected_date, "%Y-%m-%d").date()
    while current_day.isoformat() in meal_dates:
        streak += 1
        current_day -= timedelta(days=1)
    return streak


def _categorize_food(name: str) -> str:
    value = name.lower()

    if any(keyword in value for keyword in ["roti", "chapati", "rice", "biryani", "pulao", "khichdi", "naan", "kulcha", "paratha", "poori", "bhatura"]):
        return "Indian Staples"

    if any(keyword in value for keyword in ["idli", "dosa", "uttapam", "upma", "poha", "pongal", "appam", "puttu", "pesarattu", "thepla", "vada"]):
        return "Indian Breakfast"

    if any(keyword in value for keyword in ["curry", "dal", "paneer", "sabzi", "masala", "rasam", "sambar", "korma", "kofta", "bharta", "kadhi", "thoran", "avial", "chole", "rajma"]):
        return "Indian Curries and Sides"

    if any(keyword in value for keyword in ["samosa", "chaat", "puri", "pav", "pakora", "kebab", "tikki", "kachori", "dabeli", "bhel"]):
        return "Indian Snacks and Street Food"

    if any(keyword in value for keyword in ["jamun", "jalebi", "ras", "katli", "ladoo", "halwa", "kheer", "phirni", "shrikhand", "lassi", "chai", "chaas", "nimbu", "coffee"]):
        return "Indian Sweets and Drinks"

    if any(keyword in value for keyword in ["egg", "chicken", "fish", "prawn", "mutton", "beef", "turkey", "tuna", "salmon", "milk", "curd", "yogurt", "cheese", "tofu", "soy", "protein"]):
        return "Protein and Dairy"

    if any(keyword in value for keyword in ["apple", "banana", "orange", "mango", "papaya", "guava", "pineapple", "watermelon", "berry", "broccoli", "spinach", "carrot", "cucumber", "tomato", "onion", "lettuce", "beet", "cauliflower", "beans", "peas"]):
        return "Fruits and Vegetables"

    return "Others"


def _prepare_food_catalog(rows: list[sqlite3.Row]) -> tuple[list[dict], dict[str, list[dict]]]:
    catalog = []
    grouped: dict[str, list[dict]] = {category: [] for category in FOOD_CATEGORY_ORDER}

    for row in rows:
        food = dict(row)
        category = _categorize_food(food["name"])
        label = (
            f"{food['name']} "
            f"({food['calories']} kcal | P {food['protein']}g | C {food['carbs']}g | F {food['fat']}g per 100g)"
        )
        item = {
            "id": food["id"],
            "name": food["name"],
            "category": category,
            "label": label,
            "search_text": f"{food['name']} {category}".lower(),
            # CO2 usage here: heuristic score is used to keep useful foods ranked better inside each category.
            "co2_score": co2_food_heuristic_score(food),
        }
        catalog.append(item)
        grouped[category].append(item)

    for category in grouped:
        grouped[category].sort(key=lambda item: item["co2_score"], reverse=True)

    return catalog, grouped


def _table_exists(db: sqlite3.Connection, table_name: str) -> bool:
    row = db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _column_names(db: sqlite3.Connection, table_name: str) -> set[str]:
    if not _table_exists(db, table_name):
        return set()
    rows = db.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


def _migrate_schema(db: sqlite3.Connection) -> None:
    profile_columns = _column_names(db, "user_profile")
    if "id" in profile_columns and "user_id" not in profile_columns:
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profile_new (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                weight_kg REAL NOT NULL,
                height_cm REAL NOT NULL,
                activity_level TEXT NOT NULL,
                goal TEXT NOT NULL,
                daily_calories REAL NOT NULL,
                daily_protein REAL NOT NULL,
                daily_carbs REAL NOT NULL,
                daily_fat REAL NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )
        legacy_profile = db.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        if legacy_profile:
            db.execute(
                """
                INSERT INTO user_profile_new (
                    user_id, name, age, gender, weight_kg, height_cm, activity_level, goal,
                    daily_calories, daily_protein, daily_carbs, daily_fat, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1,
                    legacy_profile["name"],
                    legacy_profile["age"],
                    legacy_profile["gender"],
                    legacy_profile["weight_kg"],
                    legacy_profile["height_cm"],
                    legacy_profile["activity_level"],
                    legacy_profile["goal"],
                    legacy_profile["daily_calories"],
                    legacy_profile["daily_protein"],
                    legacy_profile["daily_carbs"],
                    legacy_profile["daily_fat"],
                    legacy_profile["updated_at"],
                ),
            )
        db.execute("DROP TABLE user_profile")
        db.execute("ALTER TABLE user_profile_new RENAME TO user_profile")
        db.execute("PRAGMA foreign_keys = ON")

    meal_columns = _column_names(db, "meal_entries")
    if "user_id" not in meal_columns:
        db.execute("ALTER TABLE meal_entries ADD COLUMN user_id INTEGER")
        db.execute("UPDATE meal_entries SET user_id = 1 WHERE user_id IS NULL")

    if "user_id" in _column_names(db, "meal_entries"):
        db.execute("CREATE INDEX IF NOT EXISTS idx_meal_entries_user ON meal_entries(user_id)")

    water_columns = _column_names(db, "water_logs")
    if water_columns and "user_id" not in water_columns:
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS water_logs_new (
                user_id INTEGER NOT NULL,
                meal_date TEXT NOT NULL,
                glasses INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, meal_date),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )
        legacy_rows = db.execute("SELECT meal_date, glasses, updated_at FROM water_logs").fetchall()
        for row in legacy_rows:
            db.execute(
                "INSERT INTO water_logs_new (user_id, meal_date, glasses, updated_at) VALUES (?, ?, ?, ?)",
                (1, row["meal_date"], row["glasses"], row["updated_at"]),
            )
        db.execute("DROP TABLE water_logs")
        db.execute("ALTER TABLE water_logs_new RENAME TO water_logs")
        db.execute("PRAGMA foreign_keys = ON")

    users_count = db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    legacy_has_data = False
    if _table_exists(db, "meal_entries"):
        legacy_has_data = db.execute("SELECT 1 FROM meal_entries LIMIT 1").fetchone() is not None
    if not legacy_has_data and _table_exists(db, "user_profile"):
        legacy_has_data = db.execute("SELECT 1 FROM user_profile LIMIT 1").fetchone() is not None

    if users_count == 0 and legacy_has_data:
        db.execute(
            """
            INSERT INTO users (id, name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                1,
                "Legacy User",
                "legacy@nutrilens.local",
                generate_password_hash("changeme123", method="pbkdf2:sha256"),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception: Exception | None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_database() -> None:
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    schema_path = os.path.join(os.path.dirname(__file__), "database", "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as schema_file:
        db.executescript(schema_file.read())
    _migrate_schema(db)
    db.commit()
    db.close()

    seed_foods(DATABASE_PATH, FOODS_CSV_PATH)


def current_user_id() -> int | None:
    return session.get("user_id")


def get_profile(user_id: int) -> dict | None:
    row = get_db().execute("SELECT * FROM user_profile WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def _build_co_coverage_meter(user_id: int) -> dict:
    db = get_db()
    profile_exists = get_profile(user_id) is not None

    meal_stats = db.execute(
        """
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT food_id) AS distinct_foods,
            COUNT(DISTINCT meal_type) AS distinct_meal_types,
            AVG(quantity) AS avg_qty,
            SUM(CASE WHEN quantity BETWEEN 10 AND 1000 THEN 1 ELSE 0 END) AS realistic_qty_count,
            AVG(f.sugar) AS avg_sugar
        FROM meal_entries m
        JOIN foods f ON m.food_id = f.id
        WHERE m.user_id = ?
        """,
        (user_id,),
    ).fetchone()

    total_rows = int(meal_stats["total_rows"] or 0)
    distinct_foods = int(meal_stats["distinct_foods"] or 0)
    distinct_meal_types = int(meal_stats["distinct_meal_types"] or 0)
    realistic_qty_count = int(meal_stats["realistic_qty_count"] or 0)

    multi_item_meal_count = db.execute(
        """
        SELECT COUNT(*) AS c FROM (
            SELECT meal_date, meal_type
            FROM meal_entries
            WHERE user_id = ?
            GROUP BY meal_date, meal_type
            HAVING COUNT(*) > 1
        )
        """,
        (user_id,),
    ).fetchone()["c"]

    water_days = db.execute(
        "SELECT COUNT(*) AS c FROM water_logs WHERE user_id = ?",
        (user_id,),
    ).fetchone()["c"]

    realistic_ratio = (realistic_qty_count / total_rows) if total_rows else 0

    co1 = min(100, (40 if profile_exists else 0) + (35 if total_rows > 0 else 0) + (25 if multi_item_meal_count > 0 else 0))
    co2 = min(
        100,
        (30 if total_rows >= 3 else (15 if total_rows > 0 else 0))
        + (35 if distinct_foods >= 8 else (20 if distinct_foods >= 3 else 0))
        + (35 if distinct_meal_types >= 3 else (15 if distinct_meal_types >= 1 else 0)),
    )
    co3 = min(100, (40 if multi_item_meal_count > 0 else 0) + int(60 * realistic_ratio))
    co4 = min(100, (35 if total_rows > 0 else 0) + (35 if water_days > 0 else 0) + (30 if profile_exists else 0))
    co5 = min(
        100,
        (45 if water_days > 0 else 0)
        + (30 if total_rows > 0 else 0)
        + (25 if meal_stats["avg_sugar"] is not None else 0),
    )

    per_co = {
        "CO1": co1,
        "CO2": co2,
        "CO3": co3,
        "CO4": co4,
        "CO5": co5,
    }
    overall = round(sum(per_co.values()) / len(per_co), 1)

    return {
        "per_co": per_co,
        "overall": overall,
        "meal_count": total_rows,
        "distinct_foods": distinct_foods,
        "multi_item_meals": int(multi_item_meal_count or 0),
    }


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if current_user_id() is None:
            flash("Please login to continue.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


@app.before_request
def load_current_user() -> None:
    user_id = current_user_id()
    if user_id is None:
        g.user = None
        return

    row = get_db().execute("SELECT id, name, email FROM users WHERE id = ?", (user_id,)).fetchone()
    g.user = dict(row) if row else None
    if g.user is None:
        session.pop("user_id", None)


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user_id() is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        db = get_db()
        try:
            name = request.form["name"].strip()
            email = request.form["email"].strip().lower()
            password = request.form["password"]

            if not name:
                raise ValueError("Name is required.")
            if "@" not in email or len(email) < 6:
                raise ValueError("Please enter a valid email address.")
            if len(password) < 6:
                raise ValueError("Password must be at least 6 characters.")

            db.execute(
                """
                INSERT INTO users (name, email, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    generate_password_hash(password, method="pbkdf2:sha256"),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            db.commit()

            user = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            session["user_id"] = user["id"]
            flash("Account created successfully.", "success")
            return redirect(url_for("profile"))
        except sqlite3.IntegrityError:
            flash("Email already registered. Please login.", "error")
        except ValueError as error:
            flash(str(error), "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user_id() is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        db = get_db()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("Welcome back.", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@app.get("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


@app.route("/")
def home():
    user_id = current_user_id()
    profile = get_profile(user_id) if user_id else None
    co_meter = _build_co_coverage_meter(user_id) if user_id else None
    return render_template("index.html", profile=profile, co_meter=co_meter)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    user_id = current_user_id()
    existing = get_profile(user_id)

    if request.method == "POST":
        try:
            name = request.form["name"].strip()
            age = int(request.form["age"])
            gender = request.form["gender"]
            weight_kg = float(request.form["weight_kg"])
            height_cm = float(request.form["height_cm"])
            activity_level = request.form["activity_level"]
            goal = request.form["goal"]

            if not name:
                raise ValueError("Name is required.")
            if age < 10 or age > 90:
                raise ValueError("Age must be between 10 and 90.")
            if weight_kg <= 0 or height_cm <= 0:
                raise ValueError("Please provide valid profile details.")
            if gender not in ALLOWED_GENDERS:
                raise ValueError("Invalid gender selected.")
            if activity_level not in ALLOWED_ACTIVITY_LEVELS:
                raise ValueError("Invalid activity level selected.")
            if goal not in ALLOWED_GOALS:
                raise ValueError("Invalid goal selected.")

            targets = calculate_daily_targets(
                age=age,
                gender=gender,
                weight_kg=weight_kg,
                height_cm=height_cm,
                activity_level=activity_level,
                goal=goal,
            )

            db.execute(
                """
                INSERT INTO user_profile (
                    user_id, name, age, gender, weight_kg, height_cm, activity_level, goal,
                    daily_calories, daily_protein, daily_carbs, daily_fat, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    name=excluded.name,
                    age=excluded.age,
                    gender=excluded.gender,
                    weight_kg=excluded.weight_kg,
                    height_cm=excluded.height_cm,
                    activity_level=excluded.activity_level,
                    goal=excluded.goal,
                    daily_calories=excluded.daily_calories,
                    daily_protein=excluded.daily_protein,
                    daily_carbs=excluded.daily_carbs,
                    daily_fat=excluded.daily_fat,
                    updated_at=excluded.updated_at
                """,
                (
                    user_id,
                    name,
                    age,
                    gender,
                    weight_kg,
                    height_cm,
                    activity_level,
                    goal,
                    targets.calories,
                    targets.protein,
                    targets.carbs,
                    targets.fat,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            db.commit()
            flash("Profile saved successfully.", "success")
            return redirect(url_for("dashboard"))
        except ValueError as error:
            flash(str(error), "error")

    return render_template("profile.html", profile=existing)


@app.route("/log-meal", methods=["GET", "POST"])
@login_required
def log_meal():
    db = get_db()
    user_id = current_user_id()
    food_rows = db.execute("SELECT * FROM foods ORDER BY name").fetchall()
    foods_catalog, foods_by_category = _prepare_food_catalog(food_rows)

    if request.method == "POST":
        try:
            meal_date = _parse_iso_date(request.form["meal_date"], "Meal date")
            meal_type = request.form["meal_type"]

            if meal_type not in MEAL_TYPES:
                raise ValueError("Invalid meal type selected.")

            food_ids = request.form.getlist("food_id[]") or request.form.getlist("food_id")
            quantities = request.form.getlist("quantity[]") or request.form.getlist("quantity")

            if len(food_ids) != len(quantities):
                raise ValueError("Meal items are incomplete. Please review and try again.")
            if not food_ids:
                raise ValueError("Add at least one food item for this meal.")

            parsed_items: list[tuple[int, float]] = []
            for raw_food_id, raw_quantity in zip(food_ids, quantities):
                if not raw_food_id.strip():
                    continue
                food_id = int(raw_food_id)
                quantity = float(raw_quantity)
                if quantity <= 0:
                    raise ValueError("Quantity must be greater than zero for all meal items.")

                food_exists = db.execute("SELECT 1 FROM foods WHERE id = ?", (food_id,)).fetchone()
                if not food_exists:
                    raise ValueError("One of the selected food items was not found.")

                parsed_items.append((food_id, quantity))

            if not parsed_items:
                raise ValueError("Add at least one valid food item for this meal.")

            # CO3 usage here: checking meal bundle constraints before final insert.
            valid_bundle, bundle_error = co3_validate_meal_bundle(parsed_items)
            if not valid_bundle:
                raise ValueError(bundle_error or "Meal bundle violates constraints.")

            created_at = datetime.now().isoformat(timespec="seconds")
            db.executemany(
                """
                INSERT INTO meal_entries (user_id, meal_date, meal_type, food_id, quantity, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (user_id, meal_date, meal_type, food_id, quantity, created_at)
                    for food_id, quantity in parsed_items
                ],
            )
            db.commit()
            flash(f"Meal logged successfully with {len(parsed_items)} item(s).", "success")
            return redirect(url_for("dashboard", date=meal_date))
        except ValueError as error:
            flash(str(error), "error")

    return render_template(
        "log_meal.html",
        foods_catalog=foods_catalog,
        foods_by_category=foods_by_category,
        food_category_order=FOOD_CATEGORY_ORDER,
        meal_types=MEAL_TYPES,
        today=datetime.today().date().isoformat(),
    )


@app.route("/edit-meal/<int:entry_id>", methods=["GET", "POST"])
@login_required
def edit_meal(entry_id: int):
    db = get_db()
    user_id = current_user_id()
    entry = db.execute("SELECT * FROM meal_entries WHERE id = ? AND user_id = ?", (entry_id, user_id)).fetchone()
    if not entry:
        flash("Meal entry not found.", "error")
        return redirect(url_for("history"))

    food_rows = db.execute("SELECT * FROM foods ORDER BY name").fetchall()
    foods_catalog, foods_by_category = _prepare_food_catalog(food_rows)

    if request.method == "POST":
        try:
            meal_date = _parse_iso_date(request.form["meal_date"], "Meal date")
            meal_type = request.form["meal_type"]
            food_id = int(request.form["food_id"])
            quantity = float(request.form["quantity"])

            if meal_type not in MEAL_TYPES:
                raise ValueError("Invalid meal type selected.")
            if quantity <= 0:
                raise ValueError("Quantity must be greater than zero.")

            food_exists = db.execute("SELECT 1 FROM foods WHERE id = ?", (food_id,)).fetchone()
            if not food_exists:
                raise ValueError("Selected food item was not found.")

            db.execute(
                """
                UPDATE meal_entries
                SET meal_date = ?, meal_type = ?, food_id = ?, quantity = ?
                WHERE id = ? AND user_id = ?
                """,
                (meal_date, meal_type, food_id, quantity, entry_id, user_id),
            )
            db.commit()
            flash("Meal updated.", "success")
            return redirect(url_for("history"))
        except ValueError as error:
            flash(str(error), "error")

    return render_template(
        "edit_meal.html",
        entry=entry,
        foods_catalog=foods_catalog,
        foods_by_category=foods_by_category,
        food_category_order=FOOD_CATEGORY_ORDER,
        meal_types=MEAL_TYPES,
    )


@app.post("/delete-meal/<int:entry_id>")
@login_required
def delete_meal(entry_id: int):
    db = get_db()
    user_id = current_user_id()
    db.execute("DELETE FROM meal_entries WHERE id = ? AND user_id = ?", (entry_id, user_id))
    db.commit()
    flash("Meal deleted.", "success")
    return redirect(url_for("history"))


@app.post("/log-water")
@login_required
def log_water():
    db = get_db()
    user_id = current_user_id()
    try:
        meal_date = _parse_iso_date(request.form["meal_date"], "Water log date")
        glasses = int(request.form["glasses"])
        if glasses < 0 or glasses > 20:
            raise ValueError("Water glasses must be between 0 and 20.")

        db.execute(
            """
            INSERT INTO water_logs (user_id, meal_date, glasses, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, meal_date) DO UPDATE SET
                glasses=excluded.glasses,
                updated_at=excluded.updated_at
            """,
            (user_id, meal_date, glasses, datetime.now().isoformat(timespec="seconds")),
        )
        db.commit()
        flash("Water intake updated.", "success")
    except ValueError as error:
        flash(str(error), "error")
        meal_date = datetime.today().date().isoformat()

    return redirect(url_for("dashboard", date=meal_date))


@app.route("/history")
@login_required
def history():
    db = get_db()
    user_id = current_user_id()
    records = db.execute(
        """
        SELECT m.id, m.meal_date, m.meal_type, m.quantity, f.name AS food_name,
               f.calories, f.protein, f.carbs, f.fat, f.sugar
        FROM meal_entries m
        JOIN foods f ON m.food_id = f.id
        WHERE m.user_id = ?
        ORDER BY m.meal_date DESC, m.created_at DESC
        LIMIT 100
        """,
        (user_id,),
    ).fetchall()

    record_dicts = [dict(row) for row in records]
    # CO2 usage here: compute practical efficiency score from meal diversity in history.
    co2_history_score = co2_history_efficiency_score(record_dicts)
    # CO3 usage here: evaluate basic constraint quality from realistic quantity and sugar safety.
    co3_history_quality = co3_history_constraint_quality(record_dicts)

    return render_template(
        "history.html",
        records=records,
        co2_history_score=co2_history_score,
        co3_history_quality=co3_history_quality,
    )


@app.route("/co-showcase")
@login_required
def co_showcase():
    # CO coverage page route for consolidated CO outputs.
    report = generate_co_showcase()
    return render_template("co_showcase.html", report=report)


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = current_user_id()
    requested_date = request.args.get("date") or datetime.today().date().isoformat()
    try:
        selected_date = _parse_iso_date(requested_date, "Dashboard date")
    except ValueError:
        selected_date = datetime.today().date().isoformat()
        flash("Invalid date format. Showing today's dashboard.", "error")

    profile_data = get_profile(user_id)

    entries = db.execute(
        """
        SELECT m.id, m.meal_date, m.meal_type, m.quantity,
               f.name, f.calories, f.protein, f.carbs, f.fat, f.fiber, f.sugar
        FROM meal_entries m
        JOIN foods f ON m.food_id = f.id
        WHERE m.meal_date = ? AND m.user_id = ?
        ORDER BY m.created_at ASC
        """,
        (selected_date, user_id),
    ).fetchall()

    entry_dicts = [dict(row) for row in entries]
    totals = summarize_entries(entry_dicts)

    meal_type_calories = {meal: 0.0 for meal in MEAL_TYPES}
    for entry in entry_dicts:
        meal_type_calories[entry["meal_type"]] += (entry["calories"] * entry["quantity"]) / 100.0
    meal_type_calories = {key: round(value, 1) for key, value in meal_type_calories.items()}

    targets = {
        "daily_calories": profile_data["daily_calories"] if profile_data else 2000,
        "daily_protein": profile_data["daily_protein"] if profile_data else 90,
        "daily_carbs": profile_data["daily_carbs"] if profile_data else 225,
        "daily_fat": profile_data["daily_fat"] if profile_data else 55,
    }

    foods = [dict(row) for row in db.execute("SELECT * FROM foods").fetchall()]

    water_row = db.execute(
        "SELECT glasses FROM water_logs WHERE user_id = ? AND meal_date = ?",
        (user_id, selected_date),
    ).fetchone()
    water_glasses = int(water_row["glasses"]) if water_row else 0

    streak_rows = db.execute(
        "SELECT DISTINCT meal_date FROM meal_entries WHERE user_id = ? AND meal_date <= ?",
        (user_id, selected_date),
    ).fetchall()
    meal_dates = {row["meal_date"] for row in streak_rows}
    streak_days = _calculate_streak(meal_dates, selected_date)

    bmi = None
    if profile_data and profile_data["height_cm"] > 0:
        height_m = profile_data["height_cm"] / 100
        bmi = round(profile_data["weight_kg"] / (height_m * height_m), 1)

    calorie_target = max(float(targets["daily_calories"]), 1.0)
    protein_target = max(float(targets["daily_protein"]), 1.0)
    calorie_score = max(0.0, 100 - (abs(totals["calories"] - calorie_target) / calorie_target) * 100)
    protein_score = max(0.0, 100 - (abs(totals["protein"] - protein_target) / protein_target) * 100)
    daily_score = int(round((calorie_score + protein_score) / 2))

    # CO1 usage here: daily state summary from current totals and target goal state.
    co1_state = co1_daily_state_summary(totals, targets)
    # CO4 usage here: utility-based daily policy to choose best action recommendation.
    co4_policy = co4_pick_daily_policy(totals, targets, water_glasses)
    # CO5 usage here: uncertainty-based dehydration risk estimate for today's context.
    co5_dehydration_risk = co5_estimate_dehydration_risk(water_glasses, totals.get("sugar", 0.0))

    recommendations = generate_recommendations(
        totals,
        targets,
        foods,
        ai_context={
            "co1_state": co1_state,
            "co4_policy": co4_policy,
            "co5_dehydration_risk": co5_dehydration_risk,
        },
    )

    start_date = datetime.strptime(selected_date, "%Y-%m-%d").date() - timedelta(days=6)
    trend_rows = db.execute(
        """
        SELECT m.meal_date,
               SUM((f.calories * m.quantity) / 100.0) AS calories,
               SUM((f.protein * m.quantity) / 100.0) AS protein
        FROM meal_entries m
        JOIN foods f ON m.food_id = f.id
        WHERE m.meal_date BETWEEN ? AND ? AND m.user_id = ?
        GROUP BY m.meal_date
        ORDER BY m.meal_date ASC
        """,
        (start_date.isoformat(), selected_date, user_id),
    ).fetchall()

    trend_map = {row["meal_date"]: row for row in trend_rows}
    trend_labels: list[str] = []
    trend_calories: list[float] = []
    trend_protein: list[float] = []

    for offset in range(7):
        day = start_date + timedelta(days=offset)
        day_key = day.isoformat()
        trend_labels.append(day.strftime("%d %b"))
        row = trend_map.get(day_key)
        trend_calories.append(round(row["calories"], 2) if row else 0)
        trend_protein.append(round(row["protein"], 2) if row else 0)

    return render_template(
        "dashboard.html",
        selected_date=selected_date,
        profile=profile_data,
        entries=entry_dicts,
        totals=totals,
        targets=targets,
        recommendations=recommendations,
        water_glasses=water_glasses,
        streak_days=streak_days,
        bmi=bmi,
        daily_score=daily_score,
        co1_state=co1_state,
        co4_policy=co4_policy,
        co5_dehydration_risk=co5_dehydration_risk,
        meal_type_calories=meal_type_calories,
        trend_labels=trend_labels,
        trend_calories=trend_calories,
        trend_protein=trend_protein,
    )


if __name__ == "__main__":
    init_database()
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
