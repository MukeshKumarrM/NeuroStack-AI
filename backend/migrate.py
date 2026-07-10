"""
Database migration script.
Run with: python migrate.py
Or: alembic upgrade head
"""
from database import engine, Base
import models.models  # noqa: F401 — ensures all models are registered

def create_all_tables():
    print("Creating all database tables...")
    Base.metadata.create_all(bind=engine)
    print("✓ Tables created successfully.")

if __name__ == "__main__":
    create_all_tables()
