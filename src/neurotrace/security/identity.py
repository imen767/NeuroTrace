import json
import os
import secrets
from contextvars import ContextVar

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBasic


actor = ContextVar("actor", default="service:local")
basic = HTTPBasic(auto_error=False)


async def identify(request: Request, credentials=Depends(basic)):
    if request.url.path in ("/", "/health"):
        yield
        return
    config = os.getenv("NEUROTRACE_USERS")
    if config is None and os.getenv("NEUROTRACE_DEMO") == "1":
        name = "demo:anonymous"
    else:
        try:
            users = json.loads(config or "{}")
            if not isinstance(users, dict) or not users or not all(
                key.strip() and isinstance(value, str) and len(value) >= 16
                for key, value in users.items()
            ):
                raise ValueError()
        except ValueError:
            raise HTTPException(503, "Configurer NEUROTRACE_USERS ou NEUROTRACE_DEMO.") from None
        if not credentials or not secrets.compare_digest(
            users.get(credentials.username, "").encode(), credentials.password.encode()
        ) or credentials.username not in users:
            raise HTTPException(401, "Identification requise", headers={"WWW-Authenticate": "Basic"})
        name = "user:" + credentials.username
    token = actor.set(name)
    try:
        yield
    finally:
        actor.reset(token)
