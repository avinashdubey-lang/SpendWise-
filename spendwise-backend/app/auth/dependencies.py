import jwt

from fastapi import Depends
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.users.models import User
from app.auth.security import SECRET_KEY, ALGORITHM

from app.core.exceptions import (
    InvalidAccessTokenError,
    AuthenticatedUserNotFoundError,
)


security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        user_id = int(payload.get("sub"))

    except (jwt.InvalidTokenError, TypeError, ValueError) as exc:
        raise InvalidAccessTokenError() from exc

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user is None:
        raise AuthenticatedUserNotFoundError()

    return user