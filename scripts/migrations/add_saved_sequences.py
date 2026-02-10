"""
Migracja: Dodanie tabeli saved_sequences.

Tabela przechowuje nazwane sekwencje zdefiniowane przez użytkowników
w Sequence Explorer.
"""
import sqlite3
import os

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
    'data', 'volley_fanatics.db'
)


def migrate():
    """Tworzy tabelę saved_sequences jeśli nie istnieje."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Sprawdź czy tabela już istnieje
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='saved_sequences'
    """)
    
    if cursor.fetchone():
        print("Tabela saved_sequences już istnieje.")
        conn.close()
        return
    
    # Utwórz tabelę
    cursor.execute("""
        CREATE TABLE saved_sequences (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            category TEXT,
            steps_json TEXT NOT NULL,
            is_public BOOLEAN DEFAULT 1,
            user_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    print("Utworzono tabelę saved_sequences.")
    
    # Dodaj przykładowe sekwencje
    example_sequences = [
        ("Atak punktowy K1", "Atak", '[{"action_type":"RECEPTION","result":"PERFECT"},{"action_type":"SET","team":"same"},{"action_type":"ATTACK","result":"POINT","team":"same"}]'),
        ("Sideout", "Atak", '[{"action_type":"SERVE"},{"action_type":"RECEPTION","team":"opponent"},{"action_type":"SET","team":"same"},{"action_type":"ATTACK","result":"POINT","team":"same"}]'),
        ("Błąd przyjęcia", "Błędy", '[{"action_type":"SERVE"},{"action_type":"RECEPTION","result":"ERROR","team":"opponent"}]'),
        ("As serwisowy", "Serwis", '[{"action_type":"SERVE","result":"POINT"}]'),
    ]
    
    for name, category, steps in example_sequences:
        try:
            cursor.execute("""
                INSERT INTO saved_sequences (name, category, steps_json, is_public)
                VALUES (?, ?, ?, 1)
            """, (name, category, steps))
        except sqlite3.IntegrityError:
            pass  # Już istnieje
    
    conn.commit()
    print(f"Dodano {len(example_sequences)} przykładowych sekwencji.")
    
    conn.close()


if __name__ == "__main__":
    migrate()
