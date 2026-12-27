
from sqlalchemy import text

from app.database.database import engine


def migrate():
    print("Adding summary tracking column...")

    with engine.begin() as connection:
        connection.execute(
            text("""
                ALTER TABLE conversations
                ADD COLUMN IF NOT EXISTS
                summary_through_message_id INTEGER;
            """)
        )

        result = connection.execute(
            text("""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_name = 'conversations'
                  AND column_name = 'summary_through_message_id';
            """)
        ).fetchone()

        if not result:
            raise RuntimeError(
                "Summary tracking column verification failed."
            )

        print("Column:", result.column_name)
        print("Type:", result.data_type)

    print("Summary tracking migration completed.")


if __name__ == "__main__":
    migrate()
