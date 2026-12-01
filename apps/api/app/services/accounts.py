"""Email codes and student account creation."""

import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from app.accounts import BATCHES, COUNTRIES
from app.config import Settings
from app.errors import AppError
from app.models import College, EmailVerification, Role, Session as DbSession, User
from app.security import hash_password, hash_token, verify_password
from app.services.mail import deliver

CODE_MINUTES = 10
TOKEN_MINUTES = 30
MAX_ATTEMPTS = 5


def college_names(db: Session) -> list[str]:
    return list(db.scalars(select(College.name).order_by(College.name)).all())


def signup_options(db: Session) -> dict:
    return {
        "countries": [{"code": code, "dial": dial, "label": f"{dial} {code}"} for code, dial in COUNTRIES],
        "universities": college_names(db),
        "batches": list(BATCHES),
    }


def list_colleges(db: Session) -> list[College]:
    return list(db.scalars(select(College).order_by(College.name)).all())


def add_college(db: Session, name: str) -> College:
    cleaned = name.strip()
    if cleaned.lower() == "others":
        raise AppError(422, "invalid_college", "Others is already available as a choice")
    existing = db.scalar(select(College).where(College.name.ilike(cleaned)))
    if existing is not None:
        raise AppError(409, "college_exists", "That college is already on the list")
    row = College(name=cleaned)
    db.add(row)
    db.flush()
    return row


def delete_college(db: Session, college_id) -> None:
    row = db.get(College, college_id)
    if row is None:
        raise AppError(404, "not_found", "College not found")
    db.delete(row)
    db.flush()


def purge_expired(db: Session) -> None:
    now = datetime.now(UTC)
    db.execute(delete(DbSession).where(DbSession.expires_at <= now))
    db.execute(
        delete(EmailVerification).where(
            or_(
                and_(EmailVerification.token_expires_at.is_(None), EmailVerification.expires_at <= now),
                and_(EmailVerification.token_expires_at.is_not(None), EmailVerification.token_expires_at <= now),
            )
        )
    )


def request_code(db: Session, settings: Settings, email: str) -> str | None:
    purge_expired(db)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise AppError(409, "account_exists", "An account with this email already exists. Sign in instead.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    row = db.get(EmailVerification, email)
    if row is None:
        row = EmailVerification(email=email, code_hash=hash_token(f"{email}:{code}"), expires_at=datetime.now(UTC))
        db.add(row)
    row.code_hash = hash_token(f"{email}:{code}")
    row.expires_at = datetime.now(UTC) + timedelta(minutes=CODE_MINUTES)
    row.attempts = 0
    row.verified_token_hash = None
    row.token_expires_at = None
    db.flush()
    sent = _send(settings, email, code)
    if settings.app_env == "development" and not sent:
        return code
    return None


def confirm_code(db: Session, email: str, code: str) -> str:
    row = db.get(EmailVerification, email)
    if row is None or row.expires_at <= datetime.now(UTC):
        raise AppError(400, "code_expired", "That code has expired. Request a new one.")
    if row.attempts >= MAX_ATTEMPTS:
        raise AppError(429, "too_many_attempts", "Too many incorrect codes. Request a new one.")
    if row.code_hash != hash_token(f"{email}:{code}"):
        row.attempts += 1
        raise AppError(401, "invalid_code", "That code does not match. Check the email and try again.")
    token = secrets.token_urlsafe(32)
    row.verified_token_hash = hash_token(token)
    row.token_expires_at = datetime.now(UTC) + timedelta(minutes=TOKEN_MINUTES)
    db.flush()
    return token


def register_user(db: Session, payload) -> User:
    _check_choice(payload.phone_country, {code for code, _dial in COUNTRIES}, "Choose a country code")
    if payload.phone_country == "IN" and len(payload.phone) != 10:
        raise AppError(422, "invalid_phone", "Enter a 10-digit mobile number")
    university = payload.university.strip()
    if not university or university.lower() == "others" or len(university) > 200:
        raise AppError(422, "invalid_college", "Enter your college name")
    _check_choice(payload.batch, set(BATCHES), "Select a batch")
    row = db.get(EmailVerification, payload.email)
    if (
        row is None
        or row.verified_token_hash != hash_token(payload.verification_token)
        or row.token_expires_at is None
        or row.token_expires_at <= datetime.now(UTC)
    ):
        raise AppError(403, "email_unverified", "Verify your email before creating an account")
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise AppError(409, "account_exists", "An account with this email already exists. Sign in instead.")
    if db.scalar(select(User.id).where(User.niat_id == payload.niat_id)):
        raise AppError(409, "niat_id_taken", "This NIAT ID is already registered")
    taken_phone = db.scalar(
        select(User.id).where(User.phone_country == payload.phone_country, User.phone == payload.phone)
    )
    if taken_phone:
        raise AppError(409, "phone_taken", "This mobile number is already registered")
    user = User(
        email=payload.email,
        name=f"{payload.first_name} {payload.last_name}",
        first_name=payload.first_name,
        last_name=payload.last_name,
        phone_country=payload.phone_country,
        phone=payload.phone,
        university=university,
        batch=payload.batch,
        niat_id=payload.niat_id,
        password_hash=hash_password(payload.password),
        email_verified_at=datetime.now(UTC),
        role=Role.student.value,
    )
    db.add(user)
    db.delete(row)
    db.flush()
    return user


STAFF_ROLES = {Role.communicator.value, Role.editor.value, Role.coordinator.value}


def list_staff(db: Session) -> list[User]:
    return list(
        db.scalars(select(User).where(User.role.in_(STAFF_ROLES)).order_by(User.name)).all()
    )


def invite_staff(db: Session, email: str, role: str) -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None and existing.password_hash:
        raise AppError(409, "account_exists", "This person already has an account. Change their role from the list.")
    if existing is not None and existing.role == Role.super_admin.value:
        raise AppError(403, "forbidden", "A super administrator cannot be invited this way")
    if existing is None:
        existing = User(email=email, name=email.split("@")[0], role=role)
        db.add(existing)
    else:
        existing.role = role
    db.flush()
    return existing


def update_staff_role(db: Session, user_id, role: str) -> User:
    user = db.get(User, user_id)
    if user is None or user.role not in STAFF_ROLES:
        raise AppError(404, "not_found", "Staff member not found")
    user.role = role
    db.flush()
    return user


def delete_staff(db: Session, actor: User, user_id) -> None:
    user = db.get(User, user_id)
    if user is None or user.role not in STAFF_ROLES:
        raise AppError(404, "not_found", "Staff member not found")
    if user.id == actor.id:
        raise AppError(403, "forbidden", "You cannot delete your own account")
    db.delete(user)
    db.flush()


def claim_staff(db: Session, payload) -> User:
    _password_ok(payload.password)
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or user.role not in STAFF_ROLES:
        raise AppError(403, "not_invited", "This email was not invited")
    if user.password_hash:
        raise AppError(409, "account_exists", "This account already has a password. Sign in instead.")
    taken = db.scalar(select(User.id).where(User.employee_id == payload.employee_id, User.id != user.id))
    if taken:
        raise AppError(409, "employee_id_taken", "This employee ID is already used")
    first, _, last = payload.name.partition(" ")
    user.name = payload.name.strip()
    user.first_name = first
    user.last_name = last or None
    user.employee_id = payload.employee_id
    user.password_hash = hash_password(payload.password)
    user.email_verified_at = datetime.now(UTC)
    db.flush()
    return user


def request_password_reset(db: Session, settings: Settings, email: str) -> str | None:
    purge_expired(db)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.password_hash:
        return None
    code = f"{secrets.randbelow(1_000_000):06d}"
    row = db.get(EmailVerification, email)
    if row is None:
        row = EmailVerification(email=email, code_hash=hash_token(f"{email}:{code}"), expires_at=datetime.now(UTC))
        db.add(row)
    row.code_hash = hash_token(f"{email}:{code}")
    row.expires_at = datetime.now(UTC) + timedelta(minutes=CODE_MINUTES)
    row.attempts = 0
    row.verified_token_hash = None
    row.token_expires_at = None
    db.flush()
    sent = _send(settings, email, code)
    if settings.app_env == "development" and not sent:
        return code
    return None


def reset_password(db: Session, email: str, code: str, password: str) -> None:
    _password_ok(password)
    row = db.get(EmailVerification, email)
    if row is None or row.expires_at <= datetime.now(UTC):
        raise AppError(400, "code_expired", "That code has expired. Request a new one.")
    if row.attempts >= MAX_ATTEMPTS:
        raise AppError(429, "too_many_attempts", "Too many incorrect codes. Request a new one.")
    if row.code_hash != hash_token(f"{email}:{code}"):
        row.attempts += 1
        raise AppError(401, "invalid_code", "That code does not match. Check the email and try again.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.password_hash:
        raise AppError(400, "code_expired", "That code has expired. Request a new one.")
    user.password_hash = hash_password(password)
    db.delete(row)
    db.flush()


def _password_ok(password: str) -> None:
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AppError(422, "invalid_password", "Use at least 8 characters, with a letter and a number")


def login_user(db: Session, email: str, password: str) -> User:
    purge_expired(db)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "invalid_login", "Email or password is incorrect")
    return user


def _check_choice(value: str, allowed: set[str], message: str) -> None:
    if value not in allowed:
        raise AppError(422, "invalid_choice", message)


def _send(settings: Settings, email: str, code: str) -> bool:
    if not settings.resend_api_key:
        if settings.app_env == "development":
            return False
        raise AppError(503, "email_unconfigured", "Email delivery is not configured")
    sent, _detail = deliver(
        settings,
        email,
        "Your HackHub verification code",
        f"Your HackHub verification code is {code}. It expires in {CODE_MINUTES} minutes.",
    )
    if sent:
        return True
    if settings.app_env == "development":
        return False
    raise AppError(502, "email_failed", "The verification email could not be sent")
