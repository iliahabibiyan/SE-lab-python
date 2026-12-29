"""Demo data with FIXED ids, so S1 can be tried (and other teams can test against it) without creating data.

Enabled with SEED_DATA=1.
"""

import json
import logging
import os
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.clients.s2_client import S2Unavailable, get_s2_client
from app.database import SessionLocal
from app.models import Account, User
from app.s2_sync import mark_pending, send_soon
from app.security import hash_password

logger = logging.getLogger("labbank")

DEMO_PASSWORD = "Str0ng-pass1"

USERS = [
    {
        "id": "0192a7e4-0000-7000-8000-000000000001",
        "national_code": "3740681241",
        "name": "Ali Rezaei",
        "birth_date": date(1995, 3, 21),
        "phone_number": "09123456789",
        "address": "Tehran, Azadi St., No. 10",
        "postal_code": "1593656789",
    },
    {
        "id": "0192a7e4-0000-7000-8000-000000000002",
        "national_code": "6907366258",
        "name": "Sara Ahmadi",
        "birth_date": date(1998, 7, 12),
        "phone_number": "09121234567",
        "address": "Tehran, Valiasr St., No. 20",
        "postal_code": "1946813561",
    },
    {
        "id": "0192a7e4-0000-7000-8000-000000000003",
        "national_code": "1000000001",
        "name": "Admin Demo",
        "birth_date": date(1990, 1, 1),
        "phone_number": "09125550000",
        "address": "Tehran, Admin St., No. 1",
        "postal_code": "1593656789",
        "role": "ADMIN",  # so that the admin requests can be tried without SQL (there is only one admin)
    },
    {
        "id": "0192a7e4-0000-7000-8000-000000000004",
        "national_code": "1000000028",
        "name": "Officer Demo",
        "birth_date": date(1992, 5, 5),
        "phone_number": "09125550001",
        "address": "Tehran, Officer St., No. 2",
        "postal_code": "1593656789",
        "role": "OFFICER",
    },
]

ACCOUNTS = [
    {
        "id": "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11",  # an ACTIVE account
        "user_id": "0192a7e4-0000-7000-8000-000000000001",
        "sheba_number": "IR740990000000000000000001",
        "status": "ACTIVE",
    },
    {
        "id": "0192a7e5-1c2d-7a90-8b33-4d6e9f0a1b22",  # a BLOCKED account
        "user_id": "0192a7e4-0000-7000-8000-000000000002",
        "sheba_number": "IR470990000000000000000002",
        "status": "BLOCKED",
    },
    {
        "id": "0192a7e5-3e4f-7b12-9c55-6f8a1b2c3d33",  # an ACTIVE account of Sara: a destination for transfers
        "user_id": "0192a7e4-0000-7000-8000-000000000002",
        "sheba_number": "IR200990000000000000000003",
        "status": "ACTIVE",
    },
]


def seed_demo_data() -> None:
    """Insert the demo users and accounts that are missing. Safe to run many times."""
    try:
        with SessionLocal() as db:
            for data in USERS:
                if db.get(User, data["id"]) is None:
                    if data.get("role") == "ADMIN" and db.scalar(select(User.id).where(User.role == "ADMIN")):
                        data = {**data, "role": "USER"}  # somebody else is the admin already
                    db.add(User(**data, password_hash=hash_password(DEMO_PASSWORD)))
            db.commit()  # the users first: accounts point to them
            for data in ACCOUNTS:
                if db.get(Account, data["id"]) is None:
                    db.add(Account(**data))
            db.commit()
    except IntegrityError as error:  # e.g. somebody already registered one of the demo national codes
        logger.warning(
            json.dumps({"level": "WARNING", "service": "S1-ACC", "event": "seed_failed", "error": str(error.orig)})
        )
    tell_s2_about_the_demo_accounts()


def tell_s2_about_the_demo_accounts() -> None:
    """Tell S2 about the demo accounts, also that one of them is BLOCKED. Repeating this is harmless, and what S2 does
    not take now (it may start later than S1) stays in s2_pending and the relay sends it again."""
    if not os.getenv("S2_BASE_URL"):
        return  # S2 is not configured (for example when S1 runs alone)
    client = get_s2_client()
    for data in ACCOUNTS:
        with SessionLocal() as db:
            if db.get(Account, data["id"]) is None:
                continue  # the demo data could not be written
            mark_pending(db, data["id"], None, send_create=True)
            db.commit()
            try:
                send_soon(db, client, data["id"])
            except S2Unavailable as error:  # S1 must start anyway
                logger.warning(
                    json.dumps(
                        {
                            "level": "WARNING",
                            "service": "S1-ACC",
                            "event": "s2_unavailable",
                            "account_id": data["id"],
                            "error": str(error),
                        }
                    )
                )
