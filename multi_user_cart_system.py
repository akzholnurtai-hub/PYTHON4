from fastapi import FastAPI, Depends, HTTPException, status, Request, Response
from typing import List, Optional
import uuid
from pydantic import BaseModel
import json
import redis

app = FastAPI()

REDIS_HOST = "localhost"
REDIS_PORT = 2028
REDIS_DB = 0

try:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_DB,
        decode_responses=True
    )
    redis_client.ping()  # Test connection
except redis.ConnectionError:
    print("Warning: Using in-memory cache instead of Redis")
    from fakeredis import FakeRedis
    redis_client = FakeRedis(decode_responses=True)


class CartItem(BaseModel):
    item_id: str
    name: str
    quantity: int
    price: float


cart_storage = {}

def get_user_cart(session_id: str) -> List[CartItem]:
    return cart_storage.get(session_id, [])

def save_user_cart(session_id: str, cart: List[CartItem], ttl: int = 1800):
    cart_storage[session_id] = cart

@app.middleware("http")
async def session_middleware(request: Request, call_next):
    response = await call_next(request)
    session_id = request.cookies.get("session_id")
    if not session_id:
        session_id = str(uuid.uuid4())
        response.set_cookie(
            key="session_id",
            value=session_id,
            max_age=1800,  # 30 minutes
            httponly=True,
            secure=True
        )
    return response
@app.post("/add-to-cart/{item_id}")
async def add_to_cart(
        item_id: str,
        request: Request,
        name: str,
        quantity: int = 1,
        price: float = 0.0
):

    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session not found"
        )

    cart = get_user_cart(session_id)

    item_exists = False
    for item in cart:
        if item.item_id == item_id:
            item.quantity += quantity
            item_exists = True
            break

    if not item_exists:
        cart.append(CartItem(
            item_id=item_id,
            name=name,
            quantity=quantity,
            price=price
        ))

    save_user_cart(session_id, cart)
    return {"message": "Item added to cart"}

@app.get("/view-cart")
async def view_cart(request: Request):

    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session not found"
        )

    cart = get_user_cart(session_id)
    total = sum(item.price * item.quantity for item in cart)
    return {
        "cart": cart,
        "total_items": len(cart),
        "total_price": total
    }

@app.post("/checkout")
async def checkout(request: Request):
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session not found"
        )

    cart = get_user_cart(session_id)
    if not cart:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty"
        )


    order_id = str(uuid.uuid4())

    redis_client.delete(f"cart:{session_id}")

    return {
        "message": "Checkout successful",
        "order_id": order_id,
        "total": sum(item.price * item.quantity for item in cart)
    }

@app.get("/health")
async def health_check():
    try:
        if not redis_client.ping():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Redis connection failed"
            )
        return {"status": "healthy"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Redis error: {str(e)}"
        )