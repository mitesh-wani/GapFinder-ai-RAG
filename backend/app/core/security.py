"""
JWT verification for Supabase Auth tokens.
Supports both modern Supabase Asymmetric Signing Keys (ES256/RS256 via JWKS)
and legacy symmetric secrets (HS256).
"""

import logging
import jwt
from fastapi import Header, HTTPException
from app.core.config import settings

logger = logging.getLogger("gapfinder")

# Cache the JWKS client instance
_jwks_client = None

def get_jwks_client():
    global _jwks_client
    if _jwks_client is None and settings.supabase_url:
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        _jwks_client = jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=3600)
    return _jwks_client


def verify_jwt(authorization: str = Header(...)) -> dict:
    """
    Verify the Supabase JWT from the Authorization header.
    Returns the decoded payload with user info.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")

    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty token")

    try:
        header = jwt.get_unverified_header(token)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Malformed token: {e}")

    alg = header.get("alg", "HS256")

    # Path 1: Asymmetric keys (ES256, RS256 - used by modern Supabase projects)
    if alg in ("ES256", "RS256", "EdDSA"):
        jwks_client = get_jwks_client()
        if jwks_client:
            try:
                signing_key = jwks_client.get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    leeway=60,
                    options={"verify_aud": False, "verify_iat": False},
                )
                return payload
            except jwt.ExpiredSignatureError:
                raise HTTPException(status_code=401, detail="Token expired. Please sign out and sign in again.")
            except Exception as e:
                logger.warning(f"JWKS verification failed for {alg}: {e}")
                # Fall through to try secret or report error
                raise HTTPException(status_code=401, detail=f"Token verification failed ({alg}): {e}")

    # Path 2: Symmetric legacy secret (HS256)
    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                leeway=60,
                options={"verify_aud": False, "verify_iat": False},
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired. Please sign out and sign in again.")
        except Exception as e:
            logger.warning(f"HS256 verification failed: {e}")

    # If both paths fail, check if token is expired
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
        import time
        if "exp" in unverified and unverified["exp"] < time.time():
            raise HTTPException(status_code=401, detail="Token expired. Please sign out and sign in again.")
    except HTTPException:
        raise
    except Exception:
        pass

    raise HTTPException(status_code=401, detail="Invalid token signature")
