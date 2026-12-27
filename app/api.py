"""Web addresses. Run: uvicorn app.api:app --reload"""
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from . import db, services as s

db.seed()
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

@app.post("/api/eval/token")
def eval_token(p: Profile):
    return {"token": s.create_user(p.diet, p.allergens, p.city, p.budget)}

@app.get("/search")
def search(cuisine: str | None = None, max_price: int | None = None,
           max_eta: int | None = None, min_rating: float = 0,
           min_spice: int = 1, uid=Depends(user)):
    return s.search(uid, cuisine, max_price, max_eta, min_rating, min_spice)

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
