import hmac
import json

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

security = HTTPBearer(auto_error=False)


def _configured_keys() -> list[tuple[str, str]]:
    raw = (settings.memcurator_api_keys or "").strip()
    if not raw:
        return [(settings.memcurator_api_key, settings.default_tenant)]
    keys: list[tuple[str, str]] = []
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                for key, tenant in data.items():
                    if str(key).strip() and str(tenant).strip():
                        keys.append((str(key).strip(), str(tenant).strip()))
        except json.JSONDecodeError:
            keys = []
    else:
        for pair in raw.split(","):
            key, sep, tenant = pair.partition(":")
            if sep and key.strip() and tenant.strip():
                keys.append((key.strip(), tenant.strip()))
    return keys or [(settings.memcurator_api_key, settings.default_tenant)]


async def get_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> str:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid api key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    for key, tenant in _configured_keys():
        if hmac.compare_digest(token, key):
            return tenant
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid api key",
        headers={"WWW-Authenticate": "Bearer"},
    )
