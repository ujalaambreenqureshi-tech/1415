import sqlite3
import os

DB_PATH = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce\heritage.db"

def migrate():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("PRAGMA table_info(orders)")
    cols = [r[1] for r in c.fetchall()]
    
    if "order_status" not in cols:
        print("Adding order_status column...")
        c.execute("ALTER TABLE orders ADD COLUMN order_status TEXT DEFAULT 'Pending'")
    
    # Update existing orders without order_status
    c.execute("UPDATE orders SET order_status = 'Pending' WHERE order_status IS NULL OR order_status = ''")
    
    conn.commit()
    
    c.execute("PRAGMA table_info(orders)")
    updated_cols = [r[1] for r in c.fetchall()]
    print("Updated columns:", updated_cols)
    conn.close()

if __name__ == "__main__":
    migrate()

