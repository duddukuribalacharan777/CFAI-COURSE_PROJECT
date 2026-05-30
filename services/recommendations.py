from __future__ import annotations


def generate_recommendations(
    totals: dict,
    targets: dict,
    foods: list[dict],
    ai_context: dict | None = None,
) -> list[str]:
    messages: list[str] = []

    calorie_gap = float(targets.get("daily_calories", 0)) - float(totals.get("calories", 0))
    protein_gap = float(targets.get("daily_protein", 0)) - float(totals.get("protein", 0))

    if calorie_gap > 300:
        messages.append(
            "You are below your calorie target. Add a balanced snack like banana with peanut butter."
        )
    elif calorie_gap < -300:
        messages.append(
            "You are over your calorie target. Consider replacing calorie-dense foods with salads or soups."
        )

    high_protein = sorted(
        foods,
        key=lambda item: float(item.get("protein", 0)) / max(float(item.get("calories", 0)), 1),
        reverse=True,
    )
    low_calorie = sorted(foods, key=lambda item: float(item.get("calories", 0)))

    if protein_gap > 20 and high_protein:
        top = high_protein[0]["name"]
        messages.append(
            f"Protein is low by {protein_gap:.0f} g. Add {top} to improve protein intake efficiently."
        )

    if float(totals.get("sugar", 0)) > 60:
        choice = low_calorie[0].get("name", "fruits") if low_calorie else "fruits"
        messages.append(
            f"Sugar intake is high. Swap sweet snacks with {choice} or unsweetened options."
        )

    if float(totals.get("fiber", 0)) < 18:
        fiber_foods = sorted(foods, key=lambda item: float(item.get("fiber", 0)), reverse=True)
        if fiber_foods:
            messages.append(
                f"Fiber is low. Try adding {fiber_foods[0].get('name', 'fiber-rich foods')} or whole grains to your meals."
            )

    if ai_context:
        # CO4 usage here: utility policy from agent layer is converted into practical suggestion.
        policy = ai_context.get("co4_policy")
        if policy == "IncreaseBalancedMeal":
            messages.append("Policy tip: increase a balanced meal portion with protein + complex carbs.")
        elif policy == "HydrateAndLightDinner":
            messages.append("Policy tip: keep dinner lighter and increase hydration this evening.")

        # CO5 usage here: uncertainty risk score is used for hydration warning.
        risk = float(ai_context.get("co5_dehydration_risk", 0))
        if risk >= 0.55:
            messages.append("Hydration risk looks high today. Drink water steadily across the next few hours.")

    if not messages:
        messages.append("Great balance today. Keep your meal pattern consistent and stay hydrated.")

    return messages[:4]
