from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DailyTargets:
    calories: float
    protein: float
    carbs: float
    fat: float


def _activity_factor(activity_level: str) -> float:
    factors = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
    }
    return factors.get(activity_level, 1.2)


def _goal_adjustment(goal: str) -> int:
    adjustments = {
        "lose": -400,
        "maintain": 0,
        "gain": 300,
    }
    return adjustments.get(goal, 0)


def calculate_daily_targets(
    age: int,
    gender: str,
    weight_kg: float,
    height_cm: float,
    activity_level: str,
    goal: str,
) -> DailyTargets:
    if gender == "male":
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    tdee = bmr * _activity_factor(activity_level)
    calories = max(1200, tdee + _goal_adjustment(goal))

    # Practical macros for general population projects.
    protein_g = (0.3 * calories) / 4
    carbs_g = (0.45 * calories) / 4
    fat_g = (0.25 * calories) / 9

    return DailyTargets(
        calories=round(calories, 0),
        protein=round(protein_g, 1),
        carbs=round(carbs_g, 1),
        fat=round(fat_g, 1),
    )


def scale_nutrition(values: dict[str, float], quantity: float) -> dict[str, float]:
    factor = quantity / 100.0
    return {
        "calories": round(values["calories"] * factor, 2),
        "protein": round(values["protein"] * factor, 2),
        "carbs": round(values["carbs"] * factor, 2),
        "fat": round(values["fat"] * factor, 2),
        "fiber": round(values["fiber"] * factor, 2),
        "sugar": round(values["sugar"] * factor, 2),
    }


def summarize_entries(entries: list[dict]) -> dict[str, float]:
    totals = {
        "calories": 0.0,
        "protein": 0.0,
        "carbs": 0.0,
        "fat": 0.0,
        "fiber": 0.0,
        "sugar": 0.0,
    }

    for entry in entries:
        scaled = scale_nutrition(entry, float(entry["quantity"]))
        for key in totals:
            totals[key] += scaled[key]

    for key in totals:
        totals[key] = round(totals[key], 2)
    return totals
