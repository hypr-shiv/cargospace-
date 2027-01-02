import argparse
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.modules.identity.models import User, UserRole


async def promote_user_to_admin(email: str | None, phone: str | None) -> None:
    if not email and not phone:
        raise SystemExit("Provide --email or --phone")

    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.email == email) if email else select(User).where(
            User.phone == phone
        )
        user = await db.scalar(stmt)
        if user is None:
            raise SystemExit("User not found. Sign in once via /login before promoting.")
        user.role = UserRole.ADMIN.value
        await db.commit()
        print(f"Promoted {user.email or user.phone} ({user.id}) to ADMIN.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Grant ADMIN role to an existing CargoShare user")
    parser.add_argument("--email", help="Registered user email")
    parser.add_argument("--phone", help="Registered user phone in +91XXXXXXXXXX format")
    args = parser.parse_args()
    asyncio.run(promote_user_to_admin(args.email, args.phone))


if __name__ == "__main__":
    main()
