# direct_db_import_fixed.py
import mysql.connector
import json
import time

def direct_db_import():
    # Your Aiven database credentials
    db_config = {
        'host': 'bearbells-db-bearbellsstockalert-cb69.i.aivencloud.com',
        'port': 18981,
        'user': 'avnadmin',
        'password': 'AVNS_vXbny3LqE9mtJYRaNjN',
        'database': 'defaultdb'
    }

    try:
        # Connect directly to database
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        
        # Load stocks from export
        with open("stocks_export.json", "r", encoding="utf-8") as f:
            stocks = json.load(f)
        
        print(f"📦 Importing {len(stocks)} stocks directly to database...")
        
        # Insert stocks
        success_count = 0
        for i, stock in enumerate(stocks):
            try:
                sql = """
                INSERT INTO stocks (symbol, name, exchange, sector, created_at) 
                VALUES (%s, %s, %s, %s, NOW())
                """
                values = (
                    stock.get('symbol'),
                    stock.get('name', ''),
                    stock.get('exchange', 'NSE'),
                    stock.get('sector')
                )
                
                cursor.execute(sql, values)
                success_count += 1
                
                if (i + 1) % 100 == 0:
                    print(f"✅ [{i+1}/{len(stocks)}] Added {stock['symbol']}...")
                    
            except mysql.connector.Error as e:
                if "Duplicate entry" in str(e):
                    print(f"⚠️  [{i+1}/{len(stocks)}] Already exists: {stock['symbol']}")
                else:
                    print(f"❌ [{i+1}/{len(stocks)}] Error with {stock['symbol']}: {e}")
        
        conn.commit()
        print(f"🎉 Direct import completed: {success_count}/{len(stocks)} stocks imported!")
        
    except Exception as e:
        print(f"❌ Database connection error: {e}")
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    direct_db_import()