from sqlalchemy.orm import Session

from app.users.models import User
from app.users.schemas import UserCreate
from app.auth.security import hash_password
from app.core.exceptions import DuplicateEmailError
from sqlalchemy.exc import IntegrityError


def create_user(db: Session, user_data: UserCreate):
    existing_user = (
        db.query(User)
        .filter(User.email == user_data.email)
        .first()
    )

    if existing_user:
        raise DuplicateEmailError()

    user = User(
        name=user_data.name,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
    )

    db.add(user)

    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        sqlstate = getattr(exc.orig, "pgcode", None)

        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if (
            sqlstate == "23505"
            and constraint_name == "users_email_key"
        ):
            raise DuplicateEmailError() from exc

        raise

    db.refresh(user)

    return user

def get_current_user_profile(current_user):
    return current_user