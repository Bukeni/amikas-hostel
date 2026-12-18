from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.database import Base, make_engine, make_session_factory
from backend.models import (
    AdminAccount,
    AdminSession,
    HostelNotice,
    MpesaRequest,
    RentCharge,
    Room,
    Tenant,
    TenantAccount,
    TenantMessage,
    TenantSession,
)
from backend.mpesa import MpesaClient
from backend.schemas import (
    AdminAccountResponse,
    AdminCreate,
    AdminPasswordChange,
    ChargeCreate,
    ChargeResponse,
    DashboardResponse,
    LoginRequest,
    LoginResponse,
    NoticeCreate,
    NoticeResponse,
    RoomResponse,
    TenantCreate,
    TenantLoginRequest,
    TenantMessageCreate,
    TenantMessageResponse,
    TenantRegistrationRequest,
    TenantPasswordChange,
    TenantRelease,
    TenantResponse,
    TermsAccept,
)

ROOT = Path(__file__).resolve().parent.parent
settings = Settings.from_env()
engine = make_engine(settings.database_url)
SessionFactory = make_session_factory(engine)
Base.metadata.create_all(engine)

app = FastAPI(title="Amikas Hostel", version="1.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def db_session() -> Session:
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return f"{salt}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split(":", 1)
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return hmac.compare_digest(candidate, digest)


def require_admin(authorization: Optional[str] = Header(default=None), db: Session = Depends(db_session)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Admin login required.")
    token = authorization.removeprefix("Bearer ").strip()
    session = db.get(AdminSession, token_hash(token))
    expires_at = session.expires_at.replace(tzinfo=timezone.utc) if session else None
    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Admin session expired.")
    account = db.get(AdminAccount, session.admin_account_id)
    if account is None:
        raise HTTPException(status_code=401, detail="Admin account not found.")
    return account


def require_tenant(authorization: Optional[str] = Header(default=None), db: Session = Depends(db_session)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Tenant login required.")
    token = authorization.removeprefix("Bearer ").strip()
    session = db.get(TenantSession, token_hash(token))
    expires_at = session.expires_at.replace(tzinfo=timezone.utc) if session else None
    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Tenant session expired.")
    account = db.get(TenantAccount, session.tenant_account_id)
    if account is None:
        raise HTTPException(status_code=401, detail="Tenant account not found.")
    return account


def seed_rooms(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(Room)) == 0:
        db.add_all(Room(number=str(number), rent_amount=10000) for number in range(1, 29))
        db.commit()


def seed_default_admin(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(AdminAccount)) == 0:
        db.add(
            AdminAccount(
                username="admin",
                display_name="Amikas Admin",
                password_hash=password_hash(settings.admin_password),
                is_primary=True,
                password_changed=False,
            )
        )
        db.commit()


def mark_overdue(db: Session) -> None:
    charges = db.scalars(
        select(RentCharge).where(
            RentCharge.status == "pending",
            RentCharge.due_date < date.today(),
        )
    ).all()
    for charge in charges:
        charge.status = "overdue"
    if charges:
        db.commit()


with SessionFactory() as db:
    seed_rooms(db)
    seed_default_admin(db)


@app.get("/", response_class=HTMLResponse)
def dashboard_page():
    return FileResponse(ROOT / "templates" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/terms", response_class=HTMLResponse)
def terms_page():
    return FileResponse(ROOT / "templates" / "terms.html")


@app.post("/api/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(db_session)):
    account = db.scalar(select(AdminAccount).where(AdminAccount.username == payload.username.lower()))
    if account is None or not verify_password(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Invalid admin username or password.")
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    db.add(
        AdminSession(
            token_hash=token_hash(token),
            admin_account_id=account.id,
            expires_at=expires,
        )
    )
    db.commit()
    return LoginResponse(
        access_token=token,
        expires_in=8 * 60 * 60,
        must_change_password=not account.password_changed,
    )


@app.get("/api/dashboard", response_model=DashboardResponse)
def dashboard(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    mark_overdue(db)
    total = db.scalar(select(func.count()).select_from(Room)) or 0
    available = db.scalar(select(func.count()).select_from(Room).where(Room.status == "available")) or 0
    occupied = db.scalar(select(func.count()).select_from(Room).where(Room.status == "occupied")) or 0
    active = db.scalar(select(func.count()).select_from(Tenant).where(Tenant.status == "active")) or 0
    outstanding = db.scalar(
        select(func.coalesce(func.sum(RentCharge.amount), 0)).where(RentCharge.status != "paid")
    ) or 0
    overdue = db.scalar(
        select(func.count()).select_from(RentCharge).where(RentCharge.status == "overdue")
    ) or 0
    return DashboardResponse(
        total_rooms=total,
        available_rooms=available,
        occupied_rooms=occupied,
        active_tenants=active,
        outstanding_amount=int(outstanding),
        overdue_charges=overdue,
    )


@app.get("/api/admin/accounts", response_model=list[AdminAccountResponse])
def admin_accounts(
    db: Session = Depends(db_session),
    _admin=Depends(require_admin),
):
    return db.scalars(select(AdminAccount).order_by(AdminAccount.created_at)).all()


@app.post("/api/admin/accounts", response_model=AdminAccountResponse)
def create_admin(
    payload: AdminCreate,
    account: AdminAccount = Depends(require_admin),
    db: Session = Depends(db_session),
):
    if not account.is_primary:
        raise HTTPException(status_code=403, detail="Only the primary admin can add administrators.")
    if db.scalar(select(AdminAccount).where(AdminAccount.username == payload.username.lower())):
        raise HTTPException(status_code=409, detail="That admin username is already taken.")
    new_account = AdminAccount(
        username=payload.username.lower(),
        display_name=payload.display_name,
        password_hash=password_hash(payload.password),
        is_primary=False,
        password_changed=True,
    )
    db.add(new_account)
    db.commit()
    db.refresh(new_account)
    return new_account


@app.post("/api/admin/password/change")
def change_admin_password(
    payload: AdminPasswordChange,
    account: AdminAccount = Depends(require_admin),
    db: Session = Depends(db_session),
):
    if not verify_password(payload.current_password, account.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different.")
    account.password_hash = password_hash(payload.new_password)
    account.password_changed = True
    db.commit()
    return {"changed": True}


@app.post("/api/tenant/register", response_model=LoginResponse)
def register_tenant(payload: TenantRegistrationRequest, db: Session = Depends(db_session)):
    tenant = db.scalar(
        select(Tenant).join(Room).where(
            Room.number == payload.room_number,
            Tenant.id_number == payload.id_number,
            Tenant.phone == payload.phone,
        )
    )
    if tenant is None:
        raise HTTPException(status_code=404, detail="No approved tenant matches those details.")
    if not tenant.account_approved:
        raise HTTPException(status_code=403, detail="Your account is waiting for admin approval.")
    if tenant.account is not None:
        raise HTTPException(status_code=409, detail="An account already exists for this tenant.")
    if db.scalar(select(TenantAccount).where(TenantAccount.username == payload.username.lower())):
        raise HTTPException(status_code=409, detail="That username is already taken.")
    account = TenantAccount(
        tenant_id=tenant.id,
        username=payload.username.lower(),
        password_hash=password_hash("user"),
        password_changed=False,
    )
    db.add(account)
    db.commit()
    return issue_tenant_session(account, db)


@app.post("/api/tenant/login", response_model=LoginResponse)
def tenant_login(payload: TenantLoginRequest, db: Session = Depends(db_session)):
    account = db.scalar(select(TenantAccount).where(TenantAccount.username == payload.username.lower()))
    if account is None or not verify_password(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Invalid tenant username or password.")
    return issue_tenant_session(account, db)


def issue_tenant_session(account: TenantAccount, db: Session) -> LoginResponse:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    db.add(TenantSession(token_hash=token_hash(token), tenant_account_id=account.id, expires_at=expires))
    db.commit()
    return LoginResponse(
        access_token=token,
        expires_in=8 * 60 * 60,
        must_change_password=not account.password_changed,
    )


@app.post("/api/tenant/password/change")
def change_tenant_password(
    payload: TenantPasswordChange,
    account: TenantAccount = Depends(require_tenant),
    db: Session = Depends(db_session),
):
    if not verify_password(payload.current_password, account.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different.")
    account.password_hash = password_hash(payload.new_password)
    account.password_changed = True
    db.commit()
    return {"changed": True}


@app.get("/api/tenant/me")
def tenant_me(account: TenantAccount = Depends(require_tenant), db: Session = Depends(db_session)):
    tenant = db.get(Tenant, account.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    mark_overdue(db)
    charges = db.scalars(select(RentCharge).where(RentCharge.tenant_id == tenant.id).order_by(RentCharge.period.desc())).all()
    notices = db.scalars(select(HostelNotice).order_by(HostelNotice.created_at.desc())).all()
    return {
        "tenant": {
            "id": tenant.id,
            "full_name": tenant.full_name,
            "room_number": tenant.room.number,
            "phone": tenant.phone,
            "rent_amount": tenant.rent_amount,
            "status": tenant.status,
            "move_in_date": tenant.move_in_date,
            "terms_accepted_at": tenant.terms_accepted_at,
        },
        "charges": [
            {
                "id": charge.id,
                "period": charge.period,
                "amount": charge.amount,
                "due_date": charge.due_date,
                "status": charge.status,
                "mpesa_receipt": charge.mpesa_receipt,
            }
            for charge in charges
        ],
        "notices": [
            {"id": notice.id, "title": notice.title, "body": notice.body, "created_at": notice.created_at}
            for notice in notices
        ],
    }


@app.post("/api/tenant/messages", response_model=TenantMessageResponse)
def create_tenant_message(
    payload: TenantMessageCreate,
    account: TenantAccount = Depends(require_tenant),
    db: Session = Depends(db_session),
):
    tenant = db.get(Tenant, account.tenant_id)
    message = TenantMessage(
        tenant_id=tenant.id,
        kind=payload.kind,
        subject=payload.subject,
        message=payload.message,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return TenantMessageResponse(
        id=message.id,
        tenant_name=tenant.full_name,
        room_number=tenant.room.number,
        kind=message.kind,
        subject=message.subject,
        message=message.message,
        status=message.status,
        created_at=message.created_at,
    )


@app.post("/api/tenant/terms/accept")
def accept_tenant_terms(
    account: TenantAccount = Depends(require_tenant),
    db: Session = Depends(db_session),
):
    tenant = db.get(Tenant, account.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    tenant.terms_accepted_at = datetime.now(timezone.utc)
    db.commit()
    return {"accepted": True, "accepted_at": tenant.terms_accepted_at}


@app.post("/api/admin/tenants/{tenant_id}/approve")
def approve_tenant(tenant_id: str, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    tenant.account_approved = True
    db.commit()
    return {"approved": True}


@app.post("/api/admin/notices", response_model=NoticeResponse)
def create_notice(payload: NoticeCreate, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    notice = HostelNotice(title=payload.title, body=payload.body, audience=payload.audience)
    db.add(notice)
    db.commit()
    db.refresh(notice)
    return notice


@app.get("/api/admin/notices", response_model=list[NoticeResponse])
def admin_notices(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    return db.scalars(select(HostelNotice).order_by(HostelNotice.created_at.desc())).all()


@app.get("/api/admin/messages", response_model=list[TenantMessageResponse])
def admin_messages(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    rows = db.scalars(select(TenantMessage).join(Tenant).join(Room).order_by(TenantMessage.created_at.desc())).all()
    return [
        TenantMessageResponse(
            id=row.id,
            tenant_name=row.tenant.full_name,
            room_number=row.tenant.room.number,
            kind=row.kind,
            subject=row.subject,
            message=row.message,
            status=row.status,
            created_at=row.created_at,
        )
        for row in rows
    ]


@app.post("/api/admin/messages/{message_id}/resolve")
def resolve_message(message_id: str, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    message = db.get(TenantMessage, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found.")
    message.status = "resolved"
    db.commit()
    return {"resolved": True}


@app.get("/api/rooms", response_model=list[RoomResponse])
def rooms(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    return db.scalars(select(Room).order_by(Room.number)).all()


@app.get("/api/tenants", response_model=list[TenantResponse])
def tenants(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    rows = db.scalars(select(Tenant).join(Room).order_by(Tenant.full_name)).all()
    return [
        TenantResponse(
            id=row.id,
            full_name=row.full_name,
            phone=row.phone,
            id_number=row.id_number,
            email=row.email,
            room_number=row.room.number,
            move_in_date=row.move_in_date,
            move_out_date=row.move_out_date,
            rent_amount=row.rent_amount,
            status=row.status,
            terms_accepted_at=row.terms_accepted_at,
        )
        for row in rows
    ]


@app.post("/api/tenants", response_model=TenantResponse)
def admit_tenant(payload: TenantCreate, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    room = db.scalar(select(Room).where(Room.number == payload.room_number))
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found.")
    if room.status != "available":
        raise HTTPException(status_code=409, detail="Room is not available.")
    tenant = Tenant(
        full_name=payload.full_name,
        phone=payload.phone,
        id_number=payload.id_number,
        email=payload.email,
        room_id=room.id,
        move_in_date=payload.move_in_date,
        rent_amount=payload.rent_amount,
        terms_accepted_at=datetime.now(timezone.utc) if payload.terms_accepted else None,
    )
    room.status = "occupied"
    db.add(tenant)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tenant could not be admitted.") from error
    db.refresh(tenant)
    return TenantResponse(
        id=tenant.id,
        full_name=tenant.full_name,
        phone=tenant.phone,
        id_number=tenant.id_number,
        email=tenant.email,
        room_number=room.number,
        move_in_date=tenant.move_in_date,
        move_out_date=tenant.move_out_date,
        rent_amount=tenant.rent_amount,
        status=tenant.status,
        terms_accepted_at=tenant.terms_accepted_at,
        account_approved=tenant.account_approved,
    )


@app.post("/api/tenants/{tenant_id}/release", response_model=TenantResponse)
def release_tenant(
    tenant_id: str,
    payload: TenantRelease,
    db: Session = Depends(db_session),
    _admin=Depends(require_admin),
):
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    if tenant.status != "active":
        raise HTTPException(status_code=409, detail="Tenant is already released.")
    if payload.move_out_date < tenant.move_in_date:
        raise HTTPException(status_code=400, detail="Move-out date cannot precede move-in date.")
    tenant.status = "released"
    tenant.move_out_date = payload.move_out_date
    tenant.room.status = "available"
    db.commit()
    db.refresh(tenant)
    return TenantResponse(
        id=tenant.id,
        full_name=tenant.full_name,
        phone=tenant.phone,
        id_number=tenant.id_number,
        email=tenant.email,
        room_number=tenant.room.number,
        move_in_date=tenant.move_in_date,
        move_out_date=tenant.move_out_date,
        rent_amount=tenant.rent_amount,
        status=tenant.status,
        terms_accepted_at=tenant.terms_accepted_at,
        account_approved=tenant.account_approved,
    )


@app.post("/api/terms/accept")
def accept_terms(payload: TermsAccept, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    tenant = db.get(Tenant, payload.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    tenant.terms_accepted_at = datetime.now(timezone.utc)
    db.commit()
    return {"accepted": True}


@app.post("/api/rent-charges", response_model=ChargeResponse)
def create_charge(payload: ChargeCreate, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    tenant = db.get(Tenant, payload.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    charge = RentCharge(
        tenant_id=tenant.id,
        period=payload.period,
        amount=payload.amount,
        due_date=payload.due_date,
    )
    db.add(charge)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A charge already exists for this tenant and period.") from error
    db.refresh(charge)
    return charge_response(charge, tenant)


def charge_response(charge: RentCharge, tenant: Tenant) -> ChargeResponse:
    return ChargeResponse(
        id=charge.id,
        tenant_id=tenant.id,
        tenant_name=tenant.full_name,
        room_number=tenant.room.number,
        period=charge.period,
        amount=charge.amount,
        due_date=charge.due_date,
        status=charge.status,
        mpesa_receipt=charge.mpesa_receipt,
    )


@app.get("/api/rent-charges", response_model=list[ChargeResponse])
def rent_charges(db: Session = Depends(db_session), _admin=Depends(require_admin)):
    mark_overdue(db)
    rows = db.scalars(select(RentCharge).join(Tenant).join(Room).order_by(RentCharge.period.desc())).all()
    return [charge_response(row, row.tenant) for row in rows]


@app.post("/api/rent-charges/{charge_id}/mpesa")
def request_mpesa(charge_id: str, db: Session = Depends(db_session), _admin=Depends(require_admin)):
    charge = db.get(RentCharge, charge_id)
    if charge is None:
        raise HTTPException(status_code=404, detail="Rent charge not found.")
    if charge.status == "paid":
        raise HTTPException(status_code=409, detail="This charge is already paid.")
    try:
        response = MpesaClient(settings).stk_push(
            charge.tenant.phone,
            charge.amount,
            f"ROOM-{charge.tenant.room.number}",
        )
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="M-Pesa service request failed.") from error
    request_row = MpesaRequest(
        charge_id=charge.id,
        phone=charge.tenant.phone,
        amount=charge.amount,
        checkout_request_id=response.get("CheckoutRequestID", ""),
        merchant_request_id=response.get("MerchantRequestID", ""),
        status="submitted",
    )
    db.add(request_row)
    db.commit()
    return {"submitted": True, "checkout_request_id": request_row.checkout_request_id}


@app.post("/api/mpesa/callback")
async def mpesa_callback(request: Request, db: Session = Depends(db_session)):
    payload = await request.json()
    callback = payload.get("Body", {}).get("stkCallback", {})
    checkout_id = callback.get("CheckoutRequestID")
    row = db.scalar(select(MpesaRequest).where(MpesaRequest.checkout_request_id == checkout_id))
    if row is None:
        raise HTTPException(status_code=404, detail="M-Pesa request not found.")
    row.result_code = str(callback.get("ResultCode", ""))
    row.result_description = callback.get("ResultDesc", "")
    if callback.get("ResultCode") == 0:
        row.status = "paid"
        row.charge.status = "paid"
        row.charge.paid_at = datetime.now(timezone.utc)
        metadata = callback.get("CallbackMetadata", {}).get("Item", [])
        receipt = next(
            (item.get("Value") for item in metadata if item.get("Name") == "MpesaReceiptNumber"),
            "",
        )
        row.charge.mpesa_receipt = str(receipt)
    else:
        row.status = "failed"
    db.commit()
    return {"received": True}
