import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def add_widget_url_column():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        print("Adding widget_url column to matches table...")
        cursor.execute("ALTER TABLE matches ADD COLUMN widget_url TEXT")
        conn.commit()
        print("Column added successfully.")
    except sqlite3.OperationalError as e:
        print(f"Column might already exist or error: {e}")
    
    conn.close()

if __name__ == "__main__":
    add_widget_url_column()
