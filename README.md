# Diet and Nutrition Analyzer (NutriLens)

NutriLens is a Flask-based web application that helps users track meals, monitor macro intake, and receive practical nutrition recommendations.

## Key Features

- User registration and login with password hashing
- Profile setup with personalized calorie and macro targets
- Meal logging with food quantity and nutrient scaling
- Dashboard with macro progress and 7-day trend charts
- Smart recommendation engine based on intake gaps
- Meal history with edit and delete operations
- Water tracker with daily glass goal progress
- Daily streak counter for meal logging consistency
- Health snapshot with BMI and simple daily nutrition score
- Seeded food dataset using CSV + SQLite storage

## Tech Stack

- Backend: Python + Flask
- Frontend: Jinja templates, custom CSS, Chart.js
- Database: SQLite
- Testing: pytest (unit + route behavior tests)

## Project Structure

- `app.py`: Flask routes, validation, and dashboard aggregation
- `config.py`: environment-aware runtime configuration
- `services/nutrition.py`: calorie/macro target math and nutrition scaling
- `services/recommendations.py`: recommendation generation
- `database/schema.sql`: SQLite schema and indexes
- `database/seed_foods.py`: initial data loader from CSV
- `data/foods.csv`: seed nutrition values
- `html_files/`: user interface HTML pages
- `css_files/style.css`: UI styling
- `tests/`: logic and route-level automated tests

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Optional: set secure app secret in terminal:

```bash
export SECRET_KEY="your-secure-key"
```

4. Run the app:

```bash
python app.py
```

5. Open `http://127.0.0.1:5000`

## Testing

Run all tests:

```bash
pytest
```

## Evaluation Checklist

Use this during your viva/demo to maximize marks:

1. Register a user and login.
2. Show profile creation with valid constraints and target generation.
3. Log meals and show nutrition totals changing on dashboard.
4. Demonstrate invalid input handling (for example invalid date or meal type).
5. Show that another user account has separate history/dashboard data.
6. Show 7-day trend chart and explain insights.
7. Update Water Tracker and show progress vs 8-glass goal.
8. Explain daily score, BMI, and streak cards.
9. Demonstrate recommendation changes based on sugar/fiber/protein gaps.
10. Edit and delete meal entries from history page.
11. Run `pytest` and show passing tests.

## Quality Improvements Included

- Stronger server-side input validation
- Safer date parsing with fallback behavior
- SQLite foreign-key enforcement on connections
- Environment-variable based secret key support
- Expanded automated tests for routes and recommendations

## Future Enhancements

- Micronutrient-focused reporting
- Exportable PDF nutrition reports
- External nutrition APIs for larger food catalogs
