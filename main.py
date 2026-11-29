import hmac
import json
import math
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

CODE = "svc-5b961490b8"
SERVICE_FEE = 15
# Set API_KEY in the host's environment variables; never commit the key.
API_KEY = os.environ.get("API_KEY", "").strip()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"status": "ok"}


@app.get("/verify")
def verify():
    return {"code": CODE}


def bad_request(message):
    return JSONResponse(status_code=400, content={"error": message})


def is_number(value):
    # bool is a subclass of int in Python, so exclude it explicitly
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


@app.post("/total")
async def total(request: Request):
    sent_key = request.headers.get("x-api-key", "")
    # If API_KEY is not configured, reject everything
    if not API_KEY or not hmac.compare_digest(sent_key.encode(), API_KEY.encode()):
        return JSONResponse(status_code=401, content={"error": "invalid or missing API key"})

    try:
        order = json.loads(await request.body())
    except (ValueError, RecursionError):
        return bad_request("body is not valid JSON")

    if not isinstance(order, dict) or not isinstance(order.get("items"), list):
        return bad_request("items must be a list")

    amount = 0
    for item in order["items"]:
        if not isinstance(item, dict):
            return bad_request("each item must be an object")

        qty = item.get("qty")
        if not is_number(qty) or qty < 1 or qty != int(qty):
            return bad_request("qty must be a whole number of at least 1")

        price = item.get("price")
        if not is_number(price) or price < 0:
            return bad_request("price must be a number of at least 0")

        if item.get("sku") != "straw":
            amount += price * int(qty)

    if order["items"]:
        amount += SERVICE_FEE
    if isinstance(amount, float) and amount.is_integer():
        amount = int(amount)
    return {"total": amount}
