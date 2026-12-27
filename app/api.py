"""Web addresses: auth, profile, commerce."""
import hashlib, json, secrets
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from . import db, services as s

db.seed()
s.run("CREATE TABLE IF NOT EXISTS accounts"
      "(email TEXT PRIMARY KEY, salt TEXT, hash TEXT, user_id INT)")
app = FastAPI(title="Twiggy")
bearer = HTTPBearer()

def user(cred=Depends(bearer)):
    try:
        return s.user_from_token(cred.credentials)
    except PermissionError:
        raise HTTPException(401, "Bad token")

@app.exception_handler(ValueError)
def bad(request: Request, error: ValueError):
    return JSONResponse({"error": str(error)}, status_code=400)

class Profile(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    budget: int = 500

class Login(BaseModel):
    email: str
    password: str

class Signup(Login, Profile):
    address: str

class ProfileUpdate(Profile):
    address: str

def hashed(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                          n=2**14, r=8, p=1).hex()

@app.post("/signup")
def signup(b: Signup):
    email = b.email.strip().lower()
    if len(b.password) < 8:
        raise ValueError("Password needs at least 8 characters")
    if s.run("SELECT 1 FROM accounts WHERE email=?", (email,))[0]:
        raise ValueError("Email already registered")
    token = s.create_user(b.diet, b.allergens, b.city, b.budget)
    uid, salt = s.user_from_token(token), secrets.token_hex(16)
    profile = {**s.profile_of(uid), "address": b.address}
    s.run("UPDATE users SET profile=? WHERE id=?", (json.dumps(profile), uid))
    s.run("INSERT INTO accounts VALUES (?,?,?,?)",
          (email, salt, hashed(b.password, salt), uid))
    return {"token": token}

@app.post("/login")
def login(b: Login):
    rows = s.run("SELECT * FROM accounts WHERE email=?", (b.email.strip().lower(),))[0]
    if not rows or not secrets.compare_digest(rows[0]["hash"], hashed(b.password, rows[0]["salt"])):
        raise HTTPException(401, "Wrong email or password")
    token = secrets.token_urlsafe(24)
    s.run("INSERT INTO tokens VALUES (?, ?)", (s.digest(token), rows[0]["user_id"]))
    return {"token": token}

@app.get("/profile")
def get_profile(uid=Depends(user)):
    return s.profile_of(uid)

@app.put("/profile")
def put_profile(b: ProfileUpdate, uid=Depends(user)):
    temp = s.user_from_token(s.create_user(b.diet, b.allergens, b.city, b.budget))
    profile = {**s.profile_of(temp), "address": b.address}
    s.run("UPDATE users SET profile=? WHERE id=?", (json.dumps(profile), uid))
    s.run("DELETE FROM cart WHERE user_id=?", (uid,))
    return profile

@app.post("/api/eval/token")
def eval_token(p: Profile):
    return {"token": s.create_user(p.diet, p.allergens, p.city, p.budget)}

@app.get("/search")
def search(cuisine: str | None = None, max_price: int | None = None,
           max_eta: int | None = None, min_rating: float = 0,
           min_spice: int = 1, uid=Depends(user)):
    return s.search(uid, cuisine, max_price, max_eta, min_rating, min_spice)

@app.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, uid=Depends(user)):
    return [d for d in s.search(uid, limit=3000) if d["restaurant_id"] == restaurant_id]

@app.post("/cart")
def add(dish_id: str, qty: int = 1, uid=Depends(user)):
    return s.add_to_cart(uid, dish_id, qty)

@app.get("/cart")
def cart(uid=Depends(user)):
    return s.view_cart(uid)

@app.post("/preview")
def preview(uid=Depends(user)):
    return s.preview_order(uid)

@app.post("/orders")
def place(confirmation_id: str, confirm_total: int | None = None, uid=Depends(user)):
    return s.place_order(uid, confirmation_id, confirm_total)

@app.get("/orders/{order_id}")
def track(order_id: int, uid=Depends(user)):
    return s.track_order(uid, order_id)

@app.post("/orders/{order_id}/cancel")
def cancel(order_id: int, uid=Depends(user)):
    return s.cancel_order(uid, order_id)
