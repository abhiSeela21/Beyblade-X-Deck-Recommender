"""Firebase Admin verification for the hosted session exchange."""

import os
import re
from contextlib import contextmanager
from threading import Lock
from time import time
from uuid import uuid4

from fastapi import HTTPException

FIREBASE_PROJECT_ID = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")


@contextmanager
def firebase_verifier(settings):
    """Share one Admin client per process, initialized only on the first exchange."""
    admin = None
    lock = Lock()

    def verify(token):
        nonlocal admin
        unavailable = HTTPException(503, "Sign-in temporarily unavailable.")
        try:
            import firebase_admin
            from firebase_admin import auth, credentials, exceptions
        except ImportError:
            raise unavailable from None
        if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"):
            raise unavailable
        with lock:
            if admin is None:
                try:
                    credential = credentials.Certificate(str(settings.firebase_credentials))
                    if credential.project_id != settings.firebase_project:
                        raise unavailable
                    admin = firebase_admin.initialize_app(
                        credential,
                        options={"projectId": settings.firebase_project, "httpTimeout": 10},
                        name=f"deck-scout-{uuid4()}",
                    )
                except (OSError, ValueError):
                    raise unavailable from None
        try:
            return auth.verify_id_token(token, app=admin, check_revoked=True)
        except (
            auth.InvalidIdTokenError,
            auth.UserDisabledError,
            auth.UserNotFoundError,
            ValueError,
        ):
            raise HTTPException(401, "Sign-in rejected.") from None
        except exceptions.FirebaseError:
            raise unavailable from None

    try:
        yield verify
    finally:
        if admin is not None:
            import firebase_admin

            firebase_admin.delete_app(admin)


def verified_identity(claims, project):
    now = int(time())
    auth_time = claims.get("auth_time")
    issued = claims.get("iat")
    expires = claims.get("exp")
    provider = claims.get("firebase")
    if (
        claims.get("aud") != project
        or claims.get("iss") != f"https://securetoken.google.com/{project}"
        or not isinstance(claims.get("uid"), str)
        or claims.get("uid") != claims.get("sub")
        or not isinstance(provider, dict)
        or provider.get("sign_in_provider") != "google.com"
        or "tenant" in provider
        or any(type(value) is not int for value in (auth_time, issued, expires))
        or not now - 300 <= auth_time <= issued <= now < expires
    ):
        raise HTTPException(401, "Sign-in rejected.")
    return claims["aud"], claims["uid"]
