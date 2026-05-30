from services.nutrition import calculate_daily_targets, scale_nutrition, summarize_entries


def test_calculate_daily_targets_has_valid_ranges():
    targets = calculate_daily_targets(
        age=21,
        gender="male",
        weight_kg=70,
        height_cm=175,
        activity_level="moderate",
        goal="maintain",
    )
    assert targets.calories >= 1200
    assert targets.protein > 0
    assert targets.carbs > 0
    assert targets.fat > 0


def test_scale_nutrition_scales_by_quantity():
    values = {
        "calories": 100,
        "protein": 10,
        "carbs": 20,
        "fat": 5,
        "fiber": 3,
        "sugar": 4,
    }
    scaled = scale_nutrition(values, 150)
    assert scaled["calories"] == 150
    assert scaled["protein"] == 15
    assert scaled["carbs"] == 30


def test_summarize_entries_totals():
    entries = [
        {
            "calories": 100,
            "protein": 10,
            "carbs": 20,
            "fat": 5,
            "fiber": 2,
            "sugar": 3,
            "quantity": 100,
        },
        {
            "calories": 200,
            "protein": 8,
            "carbs": 25,
            "fat": 7,
            "fiber": 4,
            "sugar": 2,
            "quantity": 50,
        },
    ]
    totals = summarize_entries(entries)
    assert totals["calories"] == 200
    assert totals["protein"] == 14
    assert totals["carbs"] == 32.5
