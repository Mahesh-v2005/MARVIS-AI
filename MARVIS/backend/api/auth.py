"""MARVIS Authentication API"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.auth.security import (
    authenticate_owner,
    check_login_rate_limit,
    create_device_fingerprint,
    create_owner,
    create_session,
    get_device_by_fingerprint,
    get_owner,
    record_login_attempt,
    register_device,
    revoke_session,
    verify_session,
)
from backend.core.config import settings
from backend.database.database import get_db


router = APIRouter()


class RegisterRequest(BaseModel):
    password: str = Field(..., min_length=12)


class LoginRequest(BaseModel):
    password: str


class SessionResponse(BaseModel):
    authenticated: bool
    session_token: str | None = None


@router.post("/register", response_model=SessionResponse)
async def register_owner(
    request: Request,
    data: RegisterRequest,
    db: Session = Depends(get_db)
):
    """Register the owner account"""
    if get_owner(db):
        raise HTTPException(status_code=400, detail="Owner already registered")
    
    try:
        owner = create_owner(db, data.password)
        
        # Create device for first registration
        user_agent = request.headers.get("user-agent", "unknown")
        client_ip = request.client.host if request.client else "unknown"
        fingerprint = create_device_fingerprint(user_agent, client_ip)
        
        device = register_device(
            db,
            owner.id,
            name="Primary Device",
            device_type="laptop",
            fingerprint=fingerprint,
            auto_approve=True
        )
        
        # Create session
        token = create_session(db, owner.id, device.id)
        
        return SessionResponse(authenticated=True, session_token=token)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login", response_model=SessionResponse)
async def login(
    request: Request,
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    """Owner login"""
    user_agent = request.headers.get("user-agent", "unknown")
    client_ip = request.client.host if request.client else "unknown"
    fingerprint = create_device_fingerprint(user_agent, client_ip)
    
    # Check rate limit
    if not check_login_rate_limit(db, device_fingerprint=fingerprint):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again later.")
    
    # Authenticate
    owner = authenticate_owner(db, data.password)
    
    if not owner:
        record_login_attempt(db, False, device_fingerprint=fingerprint, ip_address=client_ip)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    record_login_attempt(db, True, device_fingerprint=fingerprint, ip_address=client_ip)
    
    # Get or create device
    device = get_device_by_fingerprint(db, fingerprint)
    if not device:
        device = register_device(
            db,
            owner.id,
            name=f"Device {fingerprint[:8]}",
            device_type="unknown",
            fingerprint=fingerprint,
            auto_approve=True  # For now, auto-approve
        )
    
    # Create session
    token = create_session(db, owner.id, device.id)
    
    return SessionResponse(authenticated=True, session_token=token)


@router.post("/logout")
async def logout(
    request: Request,
    db: Session = Depends(get_db)
):
    """Logout"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    
    if token:
        revoke_session(db, token)
    
    return {"authenticated": False}


@router.get("/status")
async def auth_status(
    request: Request,
    db: Session = Depends(get_db)
):
    """Check authentication status"""
    owner_exists = get_owner(db) is not None
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    
    session = None
    if token:
        session = verify_session(db, token)
    
    return {
        "owner_registered": owner_exists,
        "authenticated": session is not None
    }
