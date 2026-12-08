from getpass import getpass

from sqlalchemy import or_, select

from Security.main1 import SessionLocal, UserRecord, get_password_hash


def main() -> None:
    username = input("Username: ").strip().casefold()
    email = input("Company email: ").strip().casefold()
    full_name = input("Full name: ").strip()
    role = input("Role (admin or ceo): ").strip().casefold()
    if role not in {"admin", "ceo"}:
        raise ValueError("Role must be admin or ceo")

    password = getpass("Password (at least 12 characters): ")
    confirmation = getpass("Confirm password: ")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    if password != confirmation:
        raise ValueError("Passwords do not match")
    if not username or not email or not full_name:
        raise ValueError("Username, email, and full name are required")

    with SessionLocal() as db:
        existing = db.scalar(
            select(UserRecord).where(
                or_(
                    UserRecord.username == username,
                    UserRecord.email == email,
                )
            )
        )
        if existing is not None:
            raise ValueError("Username or email already exists")

        user = UserRecord(
            username=username,
            email=email,
            full_name=full_name,
            hashed_password=get_password_hash(password),
            disabled=False,
            role=role,
        )
        db.add(user)
        db.commit()

    print(f"Created {role} account for {username}.")


if __name__ == "__main__":
    main()
