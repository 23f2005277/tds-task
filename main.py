from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

CODE = "svc-5b961490b8"
SERVICE_FEE = 15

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


class Item(BaseModel):
    sku: str
    price: int
    qty: int


class Order(BaseModel):
    items: list[Item]


@app.post("/total")
def total(order: Order):
    amount = sum(i.price * i.qty for i in order.items if i.sku != "straw")
    if order.items:
        amount += SERVICE_FEE
    return {"total": amount}
