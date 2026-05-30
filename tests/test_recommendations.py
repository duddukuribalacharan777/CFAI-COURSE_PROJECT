from services.recommendations import generate_recommendations


def test_generate_recommendations_flags_calorie_and_protein_gap():
    totals = {"calories": 1200, "protein": 40, "fiber": 20, "sugar": 20}
    targets = {"daily_calories": 2000, "daily_protein": 100}
    foods = [
        {"name": "Greek Yogurt", "calories": 60, "protein": 10, "fiber": 0},
        {"name": "Oats", "calories": 389, "protein": 16.9, "fiber": 10.6},
    ]

    recommendations = generate_recommendations(totals, targets, foods)

    assert any("below your calorie target" in rec for rec in recommendations)
    assert any("Protein is low" in rec for rec in recommendations)


def test_generate_recommendations_handles_high_sugar_and_low_fiber():
    totals = {"calories": 2100, "protein": 110, "fiber": 10, "sugar": 70}
    targets = {"daily_calories": 2000, "daily_protein": 90}
    foods = [
        {"name": "Apple", "calories": 52, "protein": 0.3, "fiber": 2.4},
        {"name": "Lentils", "calories": 116, "protein": 9.0, "fiber": 7.9},
    ]

    recommendations = generate_recommendations(totals, targets, foods)

    assert any("Sugar intake is high" in rec for rec in recommendations)
    assert any("Fiber is low" in rec for rec in recommendations)


def test_generate_recommendations_returns_positive_message_when_balanced():
    totals = {"calories": 2000, "protein": 95, "fiber": 25, "sugar": 25}
    targets = {"daily_calories": 2000, "daily_protein": 90}
    foods = [{"name": "Paneer", "calories": 265, "protein": 18, "fiber": 0.5}]

    recommendations = generate_recommendations(totals, targets, foods)

    assert recommendations == ["Great balance today. Keep your meal pattern consistent and stay hydrated."]
