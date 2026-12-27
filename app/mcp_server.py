"""MCP server. Run: uvicorn app.mcp_server:app"""
from contextlib import asynccontextmanager

from fastapi.responses import JSONResponse
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from pydantic import BaseModel

from . import services as s
from .api import app

mcp = MCPServer("Twiggy")

class Restaurant(BaseModel):
    restaurant_id: str
    name: str
    eta_minutes: int

class Dish(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    spice_level: int
    allergens: list[str]

class Item(BaseModel):
    dish_id: str
    name: str
    qty: int
    price: int
    restaurant_id: str

class Cart(BaseModel):
    items: list[Item]
    total: int

class Preview(Cart):
    confirmation_id: str
    over_budget: bool
    needs_extra_confirmation: bool

class Order(BaseModel):
    order_id: int
    total: int
    status: str

def bearer(headers) -> str:
    return (headers or {}).get("authorization", "").removeprefix("Bearer ").strip()

def uid(ctx: Context) -> int:
    return s.user_from_token(bearer(ctx.headers))

@mcp.tool()
def search_restaurants(ctx: Context, cuisine: str | None = None,
                       max_price: int | None = None, max_eta: int | None = None,
                       min_rating: float = 0, min_spice: int = 1) -> list[Restaurant]:
    """Find restaurants having dishes that are safe for this user."""
    found = {}
    for d in s.search(uid(ctx), cuisine, max_price, max_eta,
                      min_rating, min_spice, limit=3000):
        found.setdefault(d["restaurant_id"], Restaurant(
            restaurant_id=d["restaurant_id"], name=d["restaurant"],
            eta_minutes=d["eta_minutes"]))
    return list(found.values())[:10]

@mcp.tool()
def get_menu(ctx: Context, restaurant_id: str) -> list[Dish]:
    """List the dishes this user can safely order from a restaurant."""
    dishes = s.search(uid(ctx), limit=3000)
    return [Dish(**d) for d in dishes if d["restaurant_id"] == restaurant_id]

@mcp.tool()
def add_to_cart(ctx: Context, dish_id: str, qty: int = 1) -> Cart:
    """Set a dish's quantity in the cart. qty 0 removes it."""
    return Cart(**s.add_to_cart(uid(ctx), dish_id, qty))

@mcp.tool()
def view_cart(ctx: Context) -> Cart:
    """Show the cart and total."""
    return Cart(**s.view_cart(uid(ctx)))

@mcp.tool()
def preview_order(ctx: Context) -> Preview:
    """Preview the order. Show it to the user and wait for a yes."""
    return Preview(**s.preview_order(uid(ctx)))

@mcp.tool()
def place_order(ctx: Context, confirmation_id: str,
                confirm_total: int | None = None) -> Order:
    """Place a previewed order, only after the user says yes."""
    return Order(**s.place_order(uid(ctx), confirmation_id, confirm_total))

@mcp.tool()
def track_order(ctx: Context, order_id: int) -> Order:
    """Get the status of an order."""
    return Order(**s.track_order(uid(ctx), order_id))

@mcp.tool()
def cancel_order(ctx: Context, order_id: int) -> Order:
    """Cancel an order that is not yet being prepared."""
    return Order(**s.cancel_order(uid(ctx), order_id))

@app.middleware("http")
async def require_token(request, call_next):
    if request.url.path.startswith("/mcp"):
        try:
            s.user_from_token(bearer(request.headers))
        except PermissionError:
            return JSONResponse({"error": "Bad token"}, status_code=401)
    return await call_next(request)

mcp_app = mcp.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0")

@asynccontextmanager
async def lifespan(_):
    async with mcp.session_manager.run():
        yield

app.router.lifespan_context = lifespan
app.mount("/", mcp_app)
