
from sqlalchemy import text

from app.database.database import engine


def migrate():
    print("Starting Day 64 migration...")

    with engine.begin() as connection:
        connection.execute(
            text("""
                ALTER TABLE conversations
                ADD COLUMN IF NOT EXISTS summary TEXT;
            """)
        )

        result = connection.execute(
            text("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_name = 'conversations'
                  AND column_name = 'summary';
            """)
        ).fetchone()

        if not result:
            raise RuntimeError(
                "Migration verification failed: summary column missing."
            )

        print("Column verified:")
        print("Name:", result.column_name)
        print("Type:", result.data_type)
        print("Nullable:", result.is_nullable)

    print("Day 64 migration completed successfully.")


if __name__ == "__main__":
    migrate()
