# create_tables.py - Run this once to create missing tables
import sys
import os

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import engine, Base
# Remove this line: from app import models  # This is causing the conflict

def create_tables():
    """Create all database tables"""
    print("🔄 Creating database tables...")
    
    try:
        # This will create all tables that don't exist
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
        
        # List created tables
        tables = Base.metadata.tables.keys()
        print(f"📊 Created tables: {list(tables)}")
        
    except Exception as e:
        print(f"❌ Error creating tables: {e}")

if __name__ == "__main__":
    create_tables()