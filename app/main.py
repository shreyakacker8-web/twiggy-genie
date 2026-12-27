
import os
import json
import hmac
import hashlib
import base64
import secrets
import time

from typing import Literal
from fastapi import FastAPI, HTTPException, Header, Query
from pydantic import BaseModel, Field
from app.agent import chat_with_genie

from app.data import RESTAURANTS, DISHES, RESTAURANT_BY_ID, DISHES_BY_RESTAURANT

app = FastAPI(
    title="Twiggy Genie API",
    description="Food discovery and ordering backend",
    version="1.0.0"
)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
SECRET_KEY = os.getenv("TWIGGY_SECRET", "development-secret-change-before-deployment")


class TokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, gt=0)
class GenieChatRequest(BaseModel):
        message: str


def create_token(profile: dict) -> str:
    payload = {
        "profile": profile,
        "exp": int(time.time()) + 86400,
        "jti": secrets.token_hex(8)
    }

    encoded = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).decode().rstrip("=")

    signature = hmac.new(
        SECRET_KEY.encode(),
        encoded.encode(),
        hashlib.sha256
    ).hexdigest()

    return f"{encoded}.{signature}"


def get_profile(authorization: str | None, x_user_token: str | None):
    token = x_user_token

    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    if not token:
        raise HTTPException(status_code=401, detail="Authentication token required")

    try:
        encoded, signature = token.rsplit(".", 1)

        expected = hmac.new(
            SECRET_KEY.encode(),
            encoded.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")

        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded))

        if payload["exp"] < int(time.time()):
            raise HTTPException(status_code=401, detail="Token expired")

        return payload["profile"]

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid authentication token")


def dish_matches_profile(dish: dict, profile: dict) -> bool:
    diet = profile["diet"]

    allowed_types = {
        "veg": {"veg"},
        "jain": {"veg"},
        "eggetarian": {"veg", "egg"},
        "nonveg": {"veg", "egg", "nonveg"}
    }

    if dish["veg_type"] not in allowed_types[diet]:
        return False

    if diet == "jain" and not dish["jain_friendly"]:
        return False

    excluded_allergens = {
        allergen.lower() for allergen in profile["allergens"]
    }

    dish_allergens = {
        allergen.lower() for allergen in dish["allergens"]
    }

    if excluded_allergens.intersection(dish_allergens):
        return False

    if dish["price"] > profile["budget"]:
        return False

    return True


@app.get("/")
def root():
    return {
        "message": "Welcome to Twiggy Genie API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "restaurants": len(RESTAURANTS),
        "dishes": len(DISHES)
    }


@app.post("/api/eval/token")
def generate_user_token(request: TokenRequest):
    profile = {
        "diet": request.diet,
        "allergens": request.allergens,
        "city": request.city.strip(),
        "budget": request.budget
    }

    token = create_token(profile)

    return {"token": token}


@app.get("/api/restaurants/search")
def search_restaurants(
    query: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    profile = get_profile(authorization, x_user_token)

    results = []

    for restaurant in RESTAURANTS:
        if restaurant["city"].lower() != profile["city"].lower():
            continue

        if not restaurant["is_open"]:
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if query:
            searchable = (
                restaurant["name"] + " " +
                restaurant["cuisine"] + " " +
                restaurant["description"]
            ).lower()

            if query.lower() not in searchable:
                continue

        eligible_dishes = [
            dish for dish in DISHES_BY_RESTAURANT.get(restaurant["id"], [])
            if dish_matches_profile(dish, profile)
        ]

        if not eligible_dishes:
            continue

        results.append({
            **restaurant,
            "eligible_dish_count": len(eligible_dishes)
        })

    return {
        "count": len(results),
        "restaurants": results
    }


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    profile = get_profile(authorization, x_user_token)

    restaurant = RESTAURANT_BY_ID.get(restaurant_id)

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    if restaurant["city"].lower() != profile["city"].lower():
        raise HTTPException(status_code=404, detail="Restaurant not found in your city")

    dishes = [
        dish for dish in DISHES_BY_RESTAURANT.get(restaurant_id, [])
        if dish_matches_profile(dish, profile)
    ]

    return {
        "restaurant": restaurant,
        "count": len(dishes),
        "menu": dishes
    }

from datetime import datetime, timedelta, timezone
from uuid import uuid4


# Temporary in-memory storage.
# Replace with persistent storage before production deployment.
CARTS = {}
CONFIRMATIONS = {}
ORDERS = {}


class CartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class OrderPreviewRequest(BaseModel):
    pass


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


def session_key(authorization, x_user_token):
    token = x_user_token
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    if not token:
        raise HTTPException(status_code=401, detail="Token required")

    return hashlib.sha256(token.encode()).hexdigest()


def get_cart(key):
    return CARTS.setdefault(key, {})


@app.post("/api/cart/items")
def add_to_cart(
    request: CartItemRequest,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    profile = get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)

    dish = next((d for d in DISHES if d["id"] == request.dish_id), None)

    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")

    if not dish_matches_profile(dish, profile):
        raise HTTPException(
            status_code=403,
            detail="Dish violates your dietary, allergen or budget preferences"
        )

    restaurant = RESTAURANT_BY_ID[dish["restaurant_id"]]

    if restaurant["city"].lower() != profile["city"].lower():
        raise HTTPException(status_code=403, detail="Restaurant is outside your city")

    if not restaurant["is_open"]:
        raise HTTPException(status_code=400, detail="Restaurant is closed")

    cart = get_cart(key)

    existing_restaurants = {
        next(d for d in DISHES if d["id"] == item_id)["restaurant_id"]
        for item_id in cart
    }

    if existing_restaurants and dish["restaurant_id"] not in existing_restaurants:
        raise HTTPException(
            status_code=400,
            detail="One cart can contain dishes from only one restaurant"
        )

    cart[dish["id"]] = cart.get(dish["id"], 0) + request.quantity

    return {
        "message": "Item added",
        "dish": dish["name"],
        "quantity": cart[dish["id"]]
    }


@app.get("/api/cart")
def view_cart(
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)
    cart = get_cart(key)

    items = []
    total = 0

    for dish_id, quantity in cart.items():
        dish = next(d for d in DISHES if d["id"] == dish_id)
        subtotal = dish["price"] * quantity
        total += subtotal

        items.append({
            "dish_id": dish_id,
            "name": dish["name"],
            "quantity": quantity,
            "unit_price": dish["price"],
            "subtotal": subtotal
        })

    return {
        "items": items,
        "item_count": sum(cart.values()),
        "total": total
    }


@app.delete("/api/cart/items/{dish_id}")
def remove_from_cart(
    dish_id: str,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)
    cart = get_cart(key)

    if dish_id not in cart:
        raise HTTPException(status_code=404, detail="Item not in cart")

    del cart[dish_id]

    return {"message": "Item removed", "remaining_items": len(cart)}


@app.post("/api/orders/preview")
def preview_order(
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    profile = get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)
    cart = get_cart(key)

    if not cart:
        raise HTTPException(status_code=400, detail="Cart is empty")

    items = []
    total = 0
    prep_times = []

    for dish_id, quantity in cart.items():
        dish = next(d for d in DISHES if d["id"] == dish_id)

        if not dish_matches_profile(dish, profile):
            raise HTTPException(status_code=403, detail="Cart contains an ineligible dish")

        subtotal = dish["price"] * quantity
        total += subtotal
        prep_times.append(dish["prep_minutes"])

        items.append({
            "dish_id": dish_id,
            "name": dish["name"],
            "quantity": quantity,
            "subtotal": subtotal
        })

    if total > profile["budget"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cart total {total} exceeds budget {profile['budget']}"
        )

    confirmation_id = str(uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    CONFIRMATIONS[confirmation_id] = {
        "session": key,
        "total": total,
        "items": items,
        "expires_at": expires_at,
        "used": False
    }

    return {
        "confirmation_id": confirmation_id,
        "items": items,
        "total": total,
        "estimated_prep_minutes": max(prep_times),
        "expires_at": expires_at.isoformat(),
        "message": "Review this order. Explicit confirmation is required before placing it."
    }


@app.post("/api/orders/place")
def place_order(
    request: PlaceOrderRequest,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)

    confirmation = CONFIRMATIONS.get(request.confirmation_id)

    if not confirmation:
        raise HTTPException(status_code=400, detail="Invalid confirmation ID")

    if confirmation["session"] != key:
        raise HTTPException(status_code=403, detail="Confirmation belongs to another user")

    if confirmation["used"]:
        raise HTTPException(status_code=400, detail="Confirmation already used")

    if datetime.now(timezone.utc) > confirmation["expires_at"]:
        raise HTTPException(status_code=400, detail="Confirmation expired; preview again")

    confirmation["used"] = True

    order_id = "TG-" + uuid4().hex[:10].upper()

    ORDERS[order_id] = {
        "order_id": order_id,
        "session": key,
        "items": confirmation["items"],
        "total": confirmation["total"],
        "status": "placed",
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    CARTS[key] = {}

    return {
        "message": "Order placed successfully",
        "order": ORDERS[order_id]
    }


@app.get("/api/orders/{order_id}")
def track_order(
    order_id: str,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)

    order = ORDERS.get(order_id)

    if not order or order["session"] != key:
        raise HTTPException(status_code=404, detail="Order not found")

    return order


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    authorization: str | None = Header(default=None),
    x_user_token: str | None = Header(default=None)
):
    get_profile(authorization, x_user_token)
    key = session_key(authorization, x_user_token)

    order = ORDERS.get(order_id)

    if not order or order["session"] != key:
        raise HTTPException(status_code=404, detail="Order not found")

    if order["status"] != "placed":
        raise HTTPException(status_code=400, detail="Order cannot be cancelled")

    order["status"] = "cancelled"

    return {
        "message": "Order cancelled",
        "order_id": order_id,
        "status": order["status"]
    }
@app.post("/api/genie/chat")
async def genie_chat(
    request: GenieChatRequest,
    authorization: str = Header(None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication token required")

    token = authorization.replace("Bearer ", "", 1).strip()

    try:
        reply = await chat_with_genie(request.message, token)
        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
