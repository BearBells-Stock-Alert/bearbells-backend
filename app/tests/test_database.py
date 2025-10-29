# test_database.py
from app.database import engine, SessionLocal
from app import models
from sqlalchemy import inspect

def check_tables_exist():
    """Check if the stocks table exists in the database"""
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print("📊 Tables in database:", tables)
    
    if 'stocks' in tables:
        print("✅ Stocks table exists!")
        
        # Check table structure
        columns = inspector.get_columns('stocks')
        print("📋 Table columns:")
        for col in columns:
            print(f"  - {col['name']} ({col['type']})")
    else:
        print("❌ Stocks table missing!")

def check_stock_model():
    """Verify the Stock model is properly defined"""
    try:
        # Try to create table (won't affect existing data)
        models.Base.metadata.create_all(bind=engine)
        print("✅ Stock model is valid")
    except Exception as e:
        print("❌ Stock model error:", e)

if __name__ == "__main__":
    check_tables_exist()
    check_stock_model()