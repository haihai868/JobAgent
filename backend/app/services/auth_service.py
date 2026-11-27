from datetime import datetime, timedelta, timezone
import uuid
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.user import User
from app.models.profile import CandidateProfile
from app.models.refresh_token import RefreshToken
from app.schemas.auth import UserRegisterRequest, TokenResponse
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.core.config import settings


class AuthService:
    @staticmethod
    def register_user(db: Session, request: UserRegisterRequest) -> User:
        """Register a new user account and automatically initialize an empty CandidateProfile."""
        normalized_email = request.email.strip().lower()
        existing_user = db.query(User).filter(User.email == normalized_email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already in use. Please log in or choose a different email."
            )

        # Create new user
        user = User(
            email=normalized_email,
            password_hash=get_password_hash(request.password),
            full_name=request.full_name,
            is_active=True
        )
        db.add(user)
        db.flush()  # Generate user id

        # Automatically initialize an empty, independent CandidateProfile for the user
        empty_profile = CandidateProfile(
            user_id=user.id,
            summary="",
            target_roles=[],
            educations=[],
            skills=[],
            experiences=[],
            projects=[],
            certifications=[],
            languages=[]
        )
        db.add(empty_profile)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> User:
        """Authenticate user by email and password."""
        normalized_email = email.strip().lower()
        user = db.query(User).filter(User.email == normalized_email).first()
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account has been deactivated."
            )
        return user

    @staticmethod
    def create_user_tokens(user_id: uuid.UUID, db: Optional[Session] = None) -> TokenResponse:
        """Generate JWT Access Token and persisted rotatable Refresh Token."""
        jti = uuid.uuid4().hex
        expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        expires_at = datetime.now(timezone.utc) + expires_delta

        access_token = create_access_token(subject=str(user_id))
        refresh_token = create_refresh_token(subject=str(user_id), expires_delta=expires_delta, jti=jti)

        if db is not None:
            db.add(RefreshToken(jti=jti, user_id=user_id, expires_at=expires_at))
            db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )

    @staticmethod
    def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
        """Rotate Refresh Token and issue a new Access Token; revoke all tokens on replay."""
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token."
            )
        user_id_str = payload.get("sub")
        jti = payload.get("jti")
        try:
            user_uuid = uuid.UUID(user_id_str)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload."
            )

        if not jti or not isinstance(jti, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing token identifier."
            )

        user = db.query(User).filter(User.id == user_uuid).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User does not exist."
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account has been deactivated."
            )

        stored = (
            db.query(RefreshToken)
            .filter(RefreshToken.jti == jti, RefreshToken.user_id == user.id)
            .first()
        )
        if not stored:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token is no longer valid."
            )

        now = datetime.now(timezone.utc)
        if stored.revoked_at is not None:
            # Replay detected: revoke all remaining active refresh tokens for this user
            (
                db.query(RefreshToken)
                .filter(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                .update({"revoked_at": now}, synchronize_session=False)
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has already been used or revoked."
            )

        new_jti = uuid.uuid4().hex
        expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        stored.revoked_at = now
        stored.replaced_by_jti = new_jti
        db.add(RefreshToken(jti=new_jti, user_id=user.id, expires_at=now + expires_delta))

        new_access_token = create_access_token(subject=str(user.id))
        new_refresh_token = create_refresh_token(subject=str(user.id), expires_delta=expires_delta, jti=new_jti)
        db.commit()

        return TokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
