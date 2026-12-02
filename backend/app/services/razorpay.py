"""Thin Razorpay client. Signatures are always verified server-side; the browser is never trusted.

Docs: orders API (POST /v1/orders), checkout signature = HMAC_SHA256(order_id|payment_id, key_secret),
webhook signature = HMAC_SHA256(raw_body, webhook_secret) in X-Razorpay-Signature.
"""
import hashlib
import hmac

import httpx
from fastapi import HTTPException, status

from ..config import get_settings
from ..crypto import decrypt
from ..models import Gym

API = "https://api.razorpay.com/v1"


class RazorpayKeys:
    def __init__(self, key_id: str, key_secret: str, webhook_secret: str | None):
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret


def keys_for(gym: Gym) -> RazorpayKeys:
    if gym.razorpay_key_id and gym.razorpay_key_secret_enc:
        secret = decrypt(gym.razorpay_key_secret_enc)
        if secret:
            return RazorpayKeys(gym.razorpay_key_id, secret, decrypt(gym.razorpay_webhook_secret_enc))
    s = get_settings()
    if s.razorpay_key_id and s.razorpay_key_secret:  # single-gym fallback from env
        return RazorpayKeys(s.razorpay_key_id, s.razorpay_key_secret, s.razorpay_webhook_secret)
    raise HTTPException(status.HTTP_400_BAD_REQUEST, "Online payments are not set up for this gym")


def online_enabled(gym: Gym) -> bool:
    """True when this gym can take online payments (its own keys, or the env fallback)."""
    try:
        keys_for(gym)
        return True
    except HTTPException:
        return False


def create_order(keys: RazorpayKeys, amount_paise: int, receipt: str, notes: dict) -> dict:
    """Network call. Callers MUST release their DB connection before calling this."""
    try:
        r = httpx.post(f"{API}/orders", auth=(keys.key_id, keys.key_secret), timeout=15,
                       json={"amount": amount_paise, "currency": "INR",
                             "receipt": receipt[:40], "notes": notes})
    except httpx.HTTPError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Payment gateway unreachable, try again")
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Payment gateway rejected the order")
    return r.json()


def _hmac(secret: str, msg: bytes) -> str:
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def verify_checkout(keys: RazorpayKeys, order_id: str, payment_id: str, signature: str) -> bool:
    expected = _hmac(keys.key_secret, f"{order_id}|{payment_id}".encode())
    return hmac.compare_digest(expected, signature)


def verify_webhook(secret: str | None, body: bytes, signature: str | None) -> bool:
    if not secret or not signature:
        return False
    return hmac.compare_digest(_hmac(secret, body), signature)
