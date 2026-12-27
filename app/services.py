"""Every action. The web API (and later MCP) calls these."""
import hashlib, json, secrets, time
from math import asin, cos, radians, sin, sqrt
from .db import connect
from .rules import DIET_ALLOWS, problem

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

def run(sql, args=()):
    con = connect()
    with con:
        cur = con.execute(sql, args)
        rows, changed, last = cur.fetchall(), cur.rowcount, cur.lastrowid
    con.close()
    return rows, changed, last

def load(table, key):
    rows = run(f"SELECT data FROM {table} WHERE id=?", (key,))[0]
    if not rows:
        raise ValueError(f"{key} not found")
    return json.loads(rows[0]["data"])

def all_rows(table):
    return [json.loads(r["data"]) for r in run(f"SELECT data FROM {table}")[0]]

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def create_user(diet, allergens, city, budget=500):
    if diet not in DIET_ALLOWS:
        raise ValueError("Unknown diet")
    local = [r for r in all_rows("restaurants") if r["city"].lower() == city.lower()]
    if not local:
        raise ValueError("City not served")
    profile = {"diet": diet, "allergens": [a.lower() for a in allergens],
               "city": local[0]["city"], "budget": budget,
               "lat": sum(r["lat"] for r in local) / len(local),
               "lng": sum(r["lng"] for r in local) / len(local)}
    user_id = run("INSERT INTO users(profile) VALUES (?)", (json.dumps(profile),))[2]
    token = secrets.token_urlsafe(24)
    run("INSERT INTO tokens VALUES (?, ?)", (digest(token), user_id))
    return token

def user_from_token(token):
    rows = run("SELECT user_id FROM tokens WHERE hash=?", (digest(token),))[0]
    if not rows:
        raise PermissionError("Bad token")
    return rows[0]["user_id"]

def profile_of(user_id):
    return json.loads(run("SELECT profile FROM users WHERE id=?", (user_id,))[0][0][0])

def eta(dish, rest, p):
    a = (sin(radians(rest["lat"] - p["lat"]) / 2) ** 2 + cos(radians(p["lat"]))
         * cos(radians(rest["lat"])) * sin(radians(rest["lng"] - p["lng"]) / 2) ** 2)
    km = 12742 * asin(sqrt(a))
    return round(dish["prep_minutes"] + km / 20 * 60)  # assumes 20 km/h

def search(user_id, cuisine=None, max_price=None, max_eta=None,
           min_rating=0, min_spice=1, limit=10):
    p = profile_of(user_id)
    rests = {r["id"]: r for r in all_rows("restaurants") if r["city"] == p["city"]}
    found = []
    for d in all_rows("dishes"):
        r = rests.get(d["restaurant_id"])
        if not r or problem(d, r, p):
            continue
        minutes = eta(d, r, p)
        if ((cuisine and r["cuisine"].lower() != cuisine.lower())
                or (max_price is not None and d["price"] > max_price)
                or (max_eta is not None and minutes > max_eta)
                or d["rating"] < min_rating or d["spice_level"] < min_spice):
            continue
        found.append({**d, "restaurant": r["name"], "eta_minutes": minutes})
    return sorted(found, key=lambda d: -d["rating"])[:limit]

def view_cart(user_id):
    items = []
    for row in run("SELECT dish_id, qty FROM cart WHERE user_id=? ORDER BY dish_id",
                   (user_id,))[0]:
        d = load("dishes", row["dish_id"])
        items.append({"dish_id": d["id"], "name": d["name"], "qty": row["qty"],
                      "price": d["price"], "restaurant_id": d["restaurant_id"]})
    return {"items": items, "total": sum(i["price"] * i["qty"] for i in items)}

def check(user_id, dish_id):
    p, d = profile_of(user_id), load("dishes", dish_id)
    r = load("restaurants", d["restaurant_id"])
    reason = "Not in your city" if r["city"] != p["city"] else problem(d, r, p)
    if reason:
        raise ValueError(reason)
    return d

def add_to_cart(user_id, dish_id, qty=1):
    """Sets the quantity. qty=0 removes the dish."""
    if not 0 <= qty <= 20:
        raise ValueError("Quantity must be 0 to 20")
    if qty == 0:
        run("DELETE FROM cart WHERE user_id=? AND dish_id=?", (user_id, dish_id))
        return view_cart(user_id)
    d = check(user_id, dish_id)
    if any(i["restaurant_id"] != d["restaurant_id"] for i in view_cart(user_id)["items"]):
        raise ValueError("Cart has another restaurant. Remove those items first")
    run("INSERT OR REPLACE INTO cart VALUES (?, ?, ?)", (user_id, dish_id, qty))
    return view_cart(user_id)

def preview_order(user_id):
    cart = view_cart(user_id)
    if not cart["items"]:
        raise ValueError("Cart is empty")
    for item in cart["items"]:
        check(user_id, item["dish_id"])
    cid = secrets.token_urlsafe(16)
    run("INSERT INTO previews(id, user_id, cart, total, expires) VALUES (?,?,?,?,?)",
        (cid, user_id, json.dumps(cart), cart["total"], time.time() + 300))
    return {**cart, "confirmation_id": cid,
            "over_budget": cart["total"] > profile_of(user_id)["budget"],
            "needs_extra_confirmation": cart["total"] > 2000}

def place_order(user_id, confirmation_id, confirm_total=None):
    rows = run("SELECT * FROM previews WHERE id=? AND user_id=?",
               (confirmation_id, user_id))[0]
    if not rows or rows[0]["used"] or rows[0]["expires"] < time.time():
        raise ValueError("Invalid or expired confirmation id. Preview again")
    cart = view_cart(user_id)
    if json.loads(rows[0]["cart"]) != cart:
        raise ValueError("Cart changed. Preview again")
    for item in cart["items"]:
        check(user_id, item["dish_id"])
    if cart["total"] > 2000 and confirm_total != cart["total"]:
        raise ValueError(f"Above 2000: confirm again with confirm_total={cart['total']}")
    if not run("UPDATE previews SET used=1 WHERE id=? AND used=0", (confirmation_id,))[1]:
        raise ValueError("Already used")
    order_id = run("INSERT INTO orders(user_id, cart, total, created) VALUES (?,?,?,?)",
                   (user_id, json.dumps(cart), cart["total"], time.time()))[2]
    run("DELETE FROM cart WHERE user_id=?", (user_id,))
    return track_order(user_id, order_id)

def track_order(user_id, order_id):
    rows = run("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id))[0]
    if not rows:
        raise ValueError("Order not found")
    o = rows[0]
    stage = min(int((time.time() - o["created"]) // 30), 4)
    return {"order_id": o["id"], "total": o["total"],
            "status": "CANCELLED" if o["cancelled"] else STAGES[stage]}

def cancel_order(user_id, order_id):
    if track_order(user_id, order_id)["status"] not in STAGES[:2]:
        raise ValueError("Too late to cancel")
    run("UPDATE orders SET cancelled=1 WHERE id=? AND user_id=?", (order_id, user_id))
    return track_order(user_id, order_id)
