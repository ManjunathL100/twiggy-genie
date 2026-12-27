# Twiggy Genie
Live (temporary tunnel from my laptop): https://your-link.trycloudflare.com

MCP: https://your-link.trycloudflare.com/mcp
Order food from an AI assistant over MCP. Python, FastAPI, SQLite, MCP Python SDK, Groq.

## Run locally
    python -m venv .venv
    .venv\Scripts\activate          (Mac/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    create a .env file containing GROQ_API_KEY=...
    uvicorn app.genie:app
Chat UI: http://localhost:8000/  API docs: /docs  MCP: /mcp

## Get a test token
    POST /api/eval/token
    {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
Send it to /mcp as the header `Authorization: Bearer <token>` (Streamable HTTP).

## Tools
search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order

## Tests and evals
    python -m pytest
    python -m evals.run             (server must be running)

## Known limitations
- SQLite: users and orders can be lost when the host restarts.
- Signup, login and profile are API only (see /docs); the chat page creates test users.
- Restaurant search has no separate veg or price filter beyond diet and dish price.
- One restaurant per cart. No streaming, live tracking push or order-history memory.
- Opening hours are not checked; the is_open flag decides whether a restaurant is closed.
- Delivery time assumes 20 km/h from the city centre.
- Eval checks are automated and simple; chat memory is lost on restart.

## Eval results
| Metric | Result |
|---|---|
| Requests run | 25 |
| Task success | 11/25 |
| Constraint violations | 0 |
| Average tool calls | 1.5 |
| Average latency (s) | 2.5 |
| Average tokens | 2354 |
| Average cost | not priced |
