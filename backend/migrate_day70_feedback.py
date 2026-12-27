
from sqlalchemy import inspect

from app.database import base
from app.database.database import Base, engine
from app.models.response_feedback import ResponseFeedback


def migrate():
    print("Starting Day 70 feedback migration...")

    # Ensure all existing models are loaded.
    _ = base

    # Create only the new feedback table if it does not exist.
    Base.metadata.create_all(
        bind=engine,
        tables=[ResponseFeedback.__table__],
        checkfirst=True,
    )

    # Verify the new table.
    inspector = inspect(engine)

    if not inspector.has_table("response_feedback"):
        raise RuntimeError(
            "Migration verification failed: "
            "response_feedback table missing."
        )

    columns = inspector.get_columns("response_feedback")

    expected_columns = {
        "id",
        "user_id",
        "message_id",
        "rating",
        "comment",
        "created_at",
        "updated_at",
    }

    actual_columns = {
        column["name"] for column in columns
    }

    missing_columns = expected_columns - actual_columns

    if missing_columns:
        raise RuntimeError(
            f"Missing feedback columns: {missing_columns}"
        )

    print("\nVerified feedback table columns:")

    for column in columns:
        print(
            f"- {column['name']} "
            f"({column['type']})"
        )

    print("\nDay 70 feedback migration completed successfully.")


if __name__ == "__main__":
    migrate()
