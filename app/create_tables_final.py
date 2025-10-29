# app/create_tables_final.py
import sys
import os

# Fix the import path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Now import
from app.database import engine, Base
import app.models  # This should work now

def create_tables():
    print("🔄 Creating database tables...")
    
    try:
        # Check what tables are registered
        tables_registered = list(Base.metadata.tables.keys())
        print(f"📋 Tables registered: {tables_registered}")
        
        if not tables_registered:
            print("❌ No tables registered! Check your model imports.")
            return
        
        # Create tables
        Base.metadata.create_all(engine)
        print("✅ Tables created successfully!")
        
        # Verify in database
        from sqlalchemy import inspect
        inspector = inspect(engine)
        db_tables = inspector.get_table_names()
        print(f"📊 Actual tables in database: {db_tables}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    create_tables()