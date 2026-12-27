
import os
import httpx

from urllib.parse import urlencode
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
API_URL = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=API_KEY)


async def api(method, path, token, **kwargs):
    async with httpx.AsyncClient(timeout=30) as session:
        response = await session.request(
            method,
            API_URL + path,
            headers={"Authorization": f"Bearer {token}"},
            **kwargs
        )
        response.raise_for_status()
        return response.json()


async def run_tool(name, args, token):
    if name == "search_restaurants":
        params = urlencode({
            "city": args.get("city", ""),
            "query": args.get("query", "")
        })
        return await api("GET", f"/api/restaurants/search?{params}", token)

    if name == "get_menu":
        return await api("GET", f"/api/restaurants/{args['restaurant_id']}/menu", token)

    if name == "add_to_cart":
        return await api(
            "POST", "/api/cart/items", token,
            json={"dish_id": args["dish_id"], "quantity": args.get("quantity", 1)}
        )

    if name == "view_cart":
        return await api("GET", "/api/cart", token)

    if name == "preview_order":
        return await api("POST", "/api/orders/preview", token, json={})

    if name == "place_order":
        return await api(
            "POST", "/api/orders/place", token,
            json={"confirmation_id": args["confirmation_id"]}
        )

    if name == "track_order":
        return await api("GET", f"/api/orders/{args['order_id']}", token)

    if name == "cancel_order":
        return await api("POST", f"/api/orders/{args['order_id']}/cancel", token)

    return {"error": "Unknown tool"}


tool = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="search_restaurants",
        description="Search restaurants in the user's city.",
        parameters={
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING"},
                "city": {"type": "STRING"}
            }
        }
    ),
    types.FunctionDeclaration(
        name="get_menu",
        description="Get a restaurant menu using its restaurant ID.",
        parameters={
            "type": "OBJECT",
            "properties": {
                "restaurant_id": {"type": "STRING"}
            },
            "required": ["restaurant_id"]
        }
    ),
    types.FunctionDeclaration(
        name="add_to_cart",
        description="Add a dish to the user's cart.",
        parameters={
            "type": "OBJECT",
            "properties": {
                "dish_id": {"type": "STRING"},
                "quantity": {"type": "INTEGER"}
            },
            "required": ["dish_id"]
        }
    ),
    types.FunctionDeclaration(
        name="view_cart",
        description="View the user's shopping cart.",
        parameters={"type": "OBJECT", "properties": {}}
    ),
    types.FunctionDeclaration(
        name="preview_order",
        description="Preview the cart and generate an order confirmation ID.",
        parameters={"type": "OBJECT", "properties": {}}
    ),
    types.FunctionDeclaration(
        name="place_order",
        description="Place an order only after explicit user confirmation.",
        parameters={
            "type": "OBJECT",
            "properties": {"confirmation_id": {"type": "STRING"}},
            "required": ["confirmation_id"]
        }
    ),
    types.FunctionDeclaration(
        name="track_order",
        description="Track an existing order.",
        parameters={
            "type": "OBJECT",
            "properties": {"order_id": {"type": "STRING"}},
            "required": ["order_id"]
        }
    ),
    types.FunctionDeclaration(
        name="cancel_order",
        description="Cancel an eligible existing order.",
        parameters={
            "type": "OBJECT",
            "properties": {"order_id": {"type": "STRING"}},
            "required": ["order_id"]
        }
    )
])


async def chat_with_genie(message, token):
    contents = [
        types.Content(
            role="user",
            parts=[types.Part(text=(
                "You are Twiggy Genie, a helpful AI food ordering assistant. "
                "Use tools for real restaurant and order data. Respect dietary "
                "preferences, allergens and budget enforced by the backend. "
                "Never invent IDs, prices or availability. For ordering, first "
                "preview the order, show the total and ask for explicit confirmation. "
                "Never place an order before confirmation.\n\n"
                "User message: " + message
            ))]
        )
    ]

    for _ in range(6):
        response = await client.aio.models.generate_content(
            model="gemini-3.8-flash",
            contents=contents,
            config=types.GenerateContentConfig(
                tools=[tool],
                temperature=0.2,
                http_options=types.HttpOptions(timeout=30000)
            )
        )

        if not response.candidates:
            return "I couldn't generate a response. Please try again."

        candidate = response.candidates[0].content
        contents.append(candidate)

        calls = [
            part.function_call
            for part in candidate.parts
            if part.function_call
        ]

        if not calls:
            return response.text or "I couldn't generate a response. Please try again."

        function_responses = []

        for call in calls:
            try:
                result = await run_tool(call.name, dict(call.args or {}), token)
            except Exception as error:
                result = {"error": str(error)}

            function_responses.append(
                types.Part.from_function_response(
                    name=call.name,
                    response={"result": result}
                )
            )

        contents.append(
            types.Content(role="user", parts=function_responses)
        )

    return "I reached the tool-call limit. Please try again."
