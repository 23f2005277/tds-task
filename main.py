from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

CODE = "svc-5b961490b8"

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
