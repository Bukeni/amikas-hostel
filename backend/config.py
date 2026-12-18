import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    admin_password: str
    session_secret: str
    mpesa_consumer_key: str
    mpesa_consumer_secret: str
    mpesa_shortcode: str
    mpesa_passkey: str
    mpesa_callback_url: str
    mpesa_base_url: str
    cors_origins: list[str]

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///./amikas.db"),
            admin_password=os.getenv("ADMIN_PASSWORD", "change-me-now"),
            session_secret=os.getenv("SESSION_SECRET", "change-this-secret"),
            mpesa_consumer_key=os.getenv("MPESA_CONSUMER_KEY", ""),
            mpesa_consumer_secret=os.getenv("MPESA_CONSUMER_SECRET", ""),
            mpesa_shortcode=os.getenv("MPESA_SHORTCODE", ""),
            mpesa_passkey=os.getenv("MPESA_PASSKEY", ""),
            mpesa_callback_url=os.getenv("MPESA_CALLBACK_URL", ""),
            mpesa_base_url=os.getenv(
                "MPESA_BASE_URL", "https://sandbox.safaricom.co.ke"
            ),
            cors_origins=[
                origin.strip()
                for origin in os.getenv(
                    "CORS_ORIGINS",
                    "http://127.0.0.1:4173,http://localhost:4173",
                ).split(",")
                if origin.strip()
            ],
        )
