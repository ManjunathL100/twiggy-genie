# Architecture

    Chat page -> /chat (Genie agent + LLM) -> MCP client -> /mcp -> services -> SQLite
    AI assistants --------------------------------------> /mcp
    REST API -------------------------------------------------------> services

One FastAPI app serves everything. `services.py` holds all actions, so REST, MCP and Genie share the same rules.

## Safety in code
- `rules.py` blocks closed restaurants, allergens and diet violations at search, add, preview and place.
- `preview_order` issues a random confirmation id: tied to user and cart, valid 5 minutes, single use.
- Genie calls `place_order` only after a "yes" in a later message; above Rs 2,000 it needs two.
- On the MCP server, orders above Rs 2,000 need `confirm_total`. An external AI client could supply it itself, so the server cannot prove a human agreed.
- Restaurant descriptions are never returned by any tool, so injected text does not reach the model.

## Ask versus act
The prompt tells the agent to ask one question when a request is vague or refers to something missing, and otherwise to act. Ordering is always gated by code.

## Data
restaurants, dishes, users, accounts (scrypt hashes), tokens (stored hashed), cart, previews, orders.
Order status is computed from elapsed time.
