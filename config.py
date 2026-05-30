import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "diet_nutrition.db")
FOODS_CSV_PATH = os.path.join(BASE_DIR, "data", "foods.csv")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
