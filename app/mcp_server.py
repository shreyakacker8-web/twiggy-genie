import os
import httpx
from mcp.server.fastmcp import FastMCP
from app.data import RESTAURANTS

mcp = FastMCP("Twiggy Genie", host="127.0.0.1", port=8001)

API_URL = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000")


def auth(token):
    if not token:
        raise ValueError("A valid user token is required.")
    return {"Authorization": f"Bearer {token}"}


async def api_request(method, path, token, **kwargs):
    async with httpx.AsyncClient(base_url=API_URL, timeout=20) as client:
        response = await client.request(
            method, path, headers=auth(token), **kwargs
        )
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def search_restaurants(token: str, query: str = "", city: str = ""):
    """Search restaurants available to the authenticated user."""
    await api_request("GET", "/api/cart", token)

    results = []
    for restaurant in RESTAURANTS:
        if city and restaurant["city"].lower() != city.lower():
            continue

        searchable = (
            restaurant["name"] + " " +
            restaurant["cuisine"] + " " +
            restaurant["description"]
        ).lower()

        if query and query.lower() not in searchable:
            continue

        results.append(restaurant)

    return results[:20]


@mcp.tool()
async def get_menu(token: str, restaurant_id: str):
    """Get the menu of a restaurant."""
    return await api_request(
        "GET", f"/api/restaurants/{restaurant_id}/menu", token
    )


@mcp.tool()
async def add_to_cart(token: str, dish_id: str, quantity: int = 1):
    """Add a dish to the user's cart."""
    return await api_request(
        "POST", "/api/cart/items", token,
        json={"dish_id": dish_id, "quantity": quantity}
    )


@mcp.tool()
async def view_cart(token: str):
    """View the authenticated user's cart."""
    return await api_request("GET", "/api/cart", token)


@mcp.tool()
async def preview_order(token: str):
    """Preview the order and generate a confirmation ID."""
    return await api_request("POST", "/api/orders/preview", token, json={})


@mcp.tool()
async def place_order(token: str, confirmation_id: str):
    """Place an order using a valid, unexpired preview confirmation ID."""
    return await api_request(
        "POST", "/api/orders/place", token,
        json={"confirmation_id": confirmation_id}
    )


@mcp.tool()
async def track_order(token: str, order_id: str):
    """Track an order belonging to the authenticated user."""
    return await api_request(
        "GET", f"/api/orders/{order_id}", token
    )


@mcp.tool()
async def cancel_order(token: str, order_id: str):
    """Cancel an eligible order belonging to the authenticated user."""
    return await api_request(
        "POST", f"/api/orders/{order_id}/cancel", token
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http")