
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "twiggy_genie_v1"

def load_json(filename):
    file_path = DATA_DIR / filename
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)

RESTAURANTS = load_json("restaurants.json")
DISHES = load_json("dishes.json")
INTENTS = load_json("intents.json")

RESTAURANT_BY_ID = {
    restaurant["id"]: restaurant
    for restaurant in RESTAURANTS
}

DISHES_BY_RESTAURANT = {}

for dish in DISHES:
    DISHES_BY_RESTAURANT.setdefault(
        dish["restaurant_id"], []
    ).append(dish)

if __name__ == "__main__":
    print("Restaurants loaded:", len(RESTAURANTS))
    print("Dishes loaded:", len(DISHES))
    print("Intents loaded:", len(INTENTS))
