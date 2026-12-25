from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Demo Commerce API (Staging)")


class OrderRequest(BaseModel):
    item_id: str
    quantity: int
    coupon_code: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/orders")
def create_order(order: OrderRequest):
    # RULE-02 is properly enforced:
    if order.quantity < 1:
        raise HTTPException(status_code=422, detail="Quantity must be >= 1.")

    # BUG 1 (Violates RULE-01): Forgot to cap quantity at 4 tickets!
    # BUG 2 (Violates RULE-03): Forgot to reject 'EXPIRED50' coupon!
    discount = 0.5 if order.coupon_code == "EXPIRED50" else 0.0
    total = round(order.quantity * 100.0 * (1 - discount), 2)

    return {
        "order_id": "ORD-9001",
        "item_id": order.item_id,
        "quantity": order.quantity,
        "coupon_applied": order.coupon_code,
        "total_paid": total,
    }