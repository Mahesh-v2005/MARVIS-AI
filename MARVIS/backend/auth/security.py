"""MARVIS Authentication and Security"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.database.models import Device, LoginAttempt, Owner, Session as DBSession


# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


def generate_token() -> str:
    """Generate a secure random token"""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Hash a token for storage"""
    return hashlib.sha256(token.encode()).hexdigest()


def create_jwt_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT token"""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=1))
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm="HS256")


def verify_jwt_token(token: str) -> dict | None:
    """Verify and decode a JWT token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        return payload
    except JWTError:
        return None


def create_session(
    db: Session,
    owner_id: int,
    device_id: str | None = None,
    duration: int | None = None
) -> str:
    """Create a new session"""
    token = generate_token()
    token_hash = hash_token(token)
    
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=duration or settings.SESSION_TIMEOUT
    )
    
    session = DBSession(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        device_id=device_id,
        token_hash=token_hash,
        expires_at=expires_at
    )
    
    db.add(session)
    db.commit()
    
    return token


def verify_session(db: Session, token: str) -> DBSession | None:
    """Verify a session token"""
    if not token:
        return None
    
    token_hash = hash_token(token)
    session = db.query(DBSession).filter(
        DBSession.token_hash == token_hash,
        DBSession.revoked_at.is_(None),
        DBSession.expires_at > datetime.now(timezone.utc)
    ).first()
    
    return session


def revoke_session(db: Session, token: str) -> bool:
    """Revoke a session"""
    token_hash = hash_token(token)
    session = db.query(DBSession).filter(
        DBSession.token_hash == token_hash
    ).first()
    
    if session:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
        return True
    return False


def revoke_all_sessions(db: Session, owner_id: int, except_token: str | None = None):
    """Revoke all sessions for an owner except specified token"""
    query = db.query(DBSession).filter(
        DBSession.owner_id == owner_id,
        DBSession.revoked_at.is_(None)
    )
    
    if except_token:
        token_hash = hash_token(except_token)
        query = query.filter(DBSession.token_hash != token_hash)
    
    for session in query.all():
        session.revoked_at = datetime.now(timezone.utc)
    
    db.commit()


def check_login_rate_limit(
    db: Session,
    device_fingerprint: str | None = None,
    ip_address: str | None = None
) -> bool:
    """Check if login attempts are within rate limit"""
    cutoff = datetime.now(timezone.utc).timestamp() - settings.LOGIN_TIMEOUT
    
    query = db.query(LoginAttempt).filter(
        LoginAttempt.attempted_at > cutoff,
        LoginAttempt.successful == False
    )
    
    if device_fingerprint:
        query = query.filter(LoginAttempt.device_fingerprint == device_fingerprint)
    elif ip_address:
        query = query.filter(LoginAttempt.ip_address == ip_address)
    
    failed_attempts = query.count()
    return failed_attempts < settings.MAX_LOGIN_ATTEMPTS


def record_login_attempt(
    db: Session,
    successful: bool,
    device_fingerprint: str | None = None,
    ip_address: str | None = None
):
    """Record a login attempt"""
    attempt = LoginAttempt(
        device_fingerprint=device_fingerprint,
        ip_address=ip_address,
        attempted_at=datetime.now(timezone.utc).timestamp(),
        successful=successful
    )
    db.add(attempt)
    db.commit()
    
    # Clean old attempts (keep last 1000)
    old_attempts = db.query(LoginAttempt).order_by(
        LoginAttempt.attempted_at.desc()
    ).offset(1000).all()
    
    for attempt in old_attempts:
        db.delete(attempt)
    db.commit()


def create_device_fingerprint(user_agent: str, ip: str) -> str:
    """Create a device fingerprint"""
    data = f"{user_agent}:{ip}"
    return hashlib.sha256(data.encode()).hexdigest()


def register_device(
    db: Session,
    owner_id: int,
    name: str,
    device_type: str,
    fingerprint: str,
    auto_approve: bool = False
) -> Device:
    """Register a new device"""
    device = Device(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        name=name,
        device_type=device_type,
        fingerprint=fingerprint,
        approved=auto_approve,
        last_seen=datetime.now(timezone.utc)
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def get_device_by_fingerprint(db: Session, fingerprint: str) -> Device | None:
    """Get device by fingerprint"""
    return db.query(Device).filter(
        Device.fingerprint == fingerprint,
        Device.revoked_at.is_(None)
    ).first()


def approve_device(db: Session, device_id: str) -> bool:
    """Approve a device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if device:
        device.approved = True
        device.last_seen = datetime.now(timezone.utc)
        db.commit()
        return True
    return False


def revoke_device(db: Session, device_id: str) -> bool:
    """Revoke a device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if device:
        device.revoked_at = datetime.now(timezone.utc)
        # Revoke all sessions for this device
        for session in device.sessions:
            if not session.revoked_at:
                session.revoked_at = datetime.now(timezone.utc)
        db.commit()
        return True
    return False


def update_device_last_seen(db: Session, device_id: str):
    """Update device last seen timestamp"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if device:
        device.last_seen = datetime.now(timezone.utc)
        db.commit()


def get_owner(db: Session) -> Owner | None:
    """Get the owner account"""
    return db.query(Owner).filter(Owner.id == 1).first()


def create_owner(db: Session, password: str) -> Owner:
    """Create the owner account"""
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters")
    
    owner = Owner(
        id=1,
        password_hash=hash_password(password)
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    return owner


def authenticate_owner(db: Session, password: str) -> Owner | None:
    """Authenticate owner"""
    owner = get_owner(db)
    if not owner:
        return None
    
    if verify_password(password, owner.password_hash):
        return owner
    return None


def change_owner_password(db: Session, current_password: str, new_password: str) -> bool:
    """Change owner password"""
    owner = authenticate_owner(db, current_password)
    if not owner:
        return False
    
    if len(new_password) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters")
    
    owner.password_hash = hash_password(new_password)
    owner.updated_at = datetime.now(timezone.utc)
    db.commit()
    return True
