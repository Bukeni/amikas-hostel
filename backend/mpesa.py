from __future__ import annotations

import base64
from datetime import datetime
from typing import Optional

import httpx

from backend.config import Settings


def normalize_phone(phone: str) -> str:
    digits = "".join(character for character in phone if character.isdigit())
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    if digits.startswith("7") or digits.startswith("1"):
        digits = "254" + digits
    if len(digits) != 12 or not digits.startswith("254"):
        raise ValueError("Phone number must be a valid Kenyan mobile number.")
    return digits


class MpesaClient:
    def __init__(self, settings: Settings, http_client: Optional[httpx.Client] = None):
        self.settings = settings
        self.http = http_client or httpx.Client(timeout=20)

    def _require_credentials(self) -> None:
        required = (
            self.settings.mpesa_consumer_key,
            self.settings.mpesa_consumer_secret,
            self.settings.mpesa_shortcode,
            self.settings.mpesa_passkey,
            self.settings.mpesa_callback_url,
        )
        if not all(required):
            raise RuntimeError("M-Pesa credentials and callback URL are not configured.")

    def _token(self) -> str:
        self._require_credentials()
        response = self.http.get(
            f"{self.settings.mpesa_base_url}/oauth/v1/generate",
            params={"grant_type": "client_credentials"},
            auth=(self.settings.mpesa_consumer_key, self.settings.mpesa_consumer_secret),
        )
        response.raise_for_status()
        return response.json()["access_token"]

    def stk_push(self, phone: str, amount: int, account_reference: str) -> dict:
        phone = normalize_phone(phone)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(
            f"{self.settings.mpesa_shortcode}{self.settings.mpesa_passkey}{timestamp}".encode()
        ).decode()
        response = self.http.post(
            f"{self.settings.mpesa_base_url}/mpesa/stkpush/v1/processrequest",
            headers={"Authorization": f"Bearer {self._token()}"},
            json={
                "BusinessShortCode": self.settings.mpesa_shortcode,
                "Password": password,
                "Timestamp": timestamp,
                "TransactionType": "CustomerPayBillOnline",
                "Amount": amount,
                "PartyA": phone,
                "PartyB": self.settings.mpesa_shortcode,
                "PhoneNumber": phone,
                "CallBackURL": self.settings.mpesa_callback_url,
                "AccountReference": account_reference,
                "TransactionDesc": "Amikas Hostel rent",
            },
        )
        response.raise_for_status()
        return response.json()
