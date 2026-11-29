import hmac
import json
import math
import os
from fractions import Fraction

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

CODE = "svc-5b961490b8"
SERVICE_FEE = 15
COUPON_CODE = "ROE39"
COUPON_PAYABLE = Fraction(85, 100)  # 15% off the items
# Set API_KEY in the host's environment variables; never commit the key.
API_KEY = os.environ.get("API_KEY", "").strip()

# order_id -> total. Held in memory: cleared on restart, needs a single worker.
orders = {}

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def error(status, message):
    return JSONResponse(status_code=status, content={"error": message})


def authorized(request):
    sent_key = request.headers.get("x-api-key", "")
    # If API_KEY is not configured, reject everything
    return bool(API_KEY) and hmac.compare_digest(sent_key.encode(), API_KEY.encode())


async def read_json(request):
    try:
        return json.loads(await request.body()), None
    except (ValueError, RecursionError):
        return None, error(400, "body is not valid JSON")


def is_number(value):
    # bool is a subclass of int in Python, so exclude it explicitly
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


def compute_total(order):
    """Return (total, None) for a valid order, else (None, error response)."""
    if not isinstance(order, dict) or not isinstance(order.get("items"), list):
        return None, error(400, "items must be a list")

    amount = 0
    for item in order["items"]:
        if not isinstance(item, dict):
            return None, error(400, "each item must be an object")

        qty = item.get("qty")
        if not is_number(qty) or qty < 1 or qty != int(qty):
            return None, error(400, "qty must be a whole number of at least 1")

        price = item.get("price")
        if not is_number(price) or price < 0:
            return None, error(400, "price must be a number of at least 0")

        if item.get("sku") != "straw":
            amount += price * int(qty)

    discounted = order.get("coupon") == COUPON_CODE
    if discounted:
        # Exact arithmetic, so that .5 cases round correctly
        amount = Fraction(str(amount)) * COUPON_PAYABLE
    if order["items"]:
        amount += SERVICE_FEE
    if discounted:
        # Half rounds up (Python's round() would round half to even)
        amount = math.floor(amount + Fraction(1, 2))
    if isinstance(amount, float) and amount.is_integer():
        amount = int(amount)
    return amount, None


@app.get("/")
def home():
    return {"status": "ok"}


@app.get("/verify")
def verify():
    return {"code": CODE}


@app.post("/total")
async def total(request: Request):
    if not authorized(request):
        return error(401, "invalid or missing API key")
    order, problem = await read_json(request)
    if problem:
        return problem
    amount, problem = compute_total(order)
    if problem:
        return problem
    return {"total": amount}


@app.post("/orders")
async def create_order(request: Request):
    if not authorized(request):
        return error(401, "invalid or missing API key")
    order, problem = await read_json(request)
    if problem:
        return problem
    amount, problem = compute_total(order)
    if problem:
        return problem

    order_id = order.get("order_id")
    if not isinstance(order_id, str) or not order_id:
        return error(400, "order_id must be a non-empty string")

    # No await between the check and the insert, so concurrent retries
    # cannot store the same order twice.
    is_new = order_id not in orders
    if is_new:
        orders[order_id] = amount
    return JSONResponse(
        status_code=201 if is_new else 200,
        content={"order_id": order_id, "total": orders[order_id]},
    )


# async keeps this on the same thread as create_order
@app.get("/orders/summary")
async def summary(request: Request):
    if not authorized(request):
        return error(401, "invalid or missing API key")
    return {"count": len(orders), "revenue": sum(orders.values())}
