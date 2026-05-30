import csv
import sqlite3
from pathlib import Path


def seed_foods(database_path: str, csv_path: str) -> None:
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    with Path(csv_path).open("r", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        records = [
            (
                row["name"],
                float(row["calories"]),
                float(row["protein"]),
                float(row["carbs"]),
                float(row["fat"]),
                float(row["fiber"]),
                float(row["sugar"]),
            )
            for row in reader
        ]

    cur.executemany(
        """
        INSERT INTO foods (name, calories, protein, carbs, fat, fiber, sugar)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            calories=excluded.calories,
            protein=excluded.protein,
            carbs=excluded.carbs,
            fat=excluded.fat,
            fiber=excluded.fiber,
            sugar=excluded.sugar
        """,
        records,
    )
    conn.commit()
    conn.close()
