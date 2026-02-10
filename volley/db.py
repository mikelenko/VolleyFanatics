"""
Moduł narzędzi bazodanowych dla VolleyFanatics.
Centralne miejsce dla połączeń z bazą danych i typowych zapytań.

Ten moduł zapewnia:
- Jednolity sposób łączenia się z bazą SQLite
- Ładowanie wydarzeń (events) do pandas DataFrame
- Pomocnicze funkcje zapytań
"""
import sqlite3
import pandas as pd
import os


# =============================================================================
# KONFIGURACJA ŚCIEŻKI DO BAZY DANYCH
# =============================================================================
# Domyślna ścieżka do bazy danych - względem lokalizacji tego pliku
# Struktura: volley/db.py -> ../data/volley_fanatics.db
DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'volley_fanatics.db')


def get_connection(db_path=None):
    """
    Tworzy połączenie z bazą SQLite z Row factory.
    
    Row factory pozwala na dostęp do kolumn po nazwie (row['column'])
    zamiast tylko po indeksie (row[0]).
    
    Argumenty:
        db_path: Opcjonalna ścieżka do bazy. Jeśli None, używa DEFAULT_DB_PATH.
        
    Zwraca:
        Obiekt połączenia sqlite3.Connection
        
    Przykład:
        >>> conn = get_connection()
        >>> cursor = conn.cursor()
        >>> cursor.execute("SELECT * FROM matches LIMIT 1")
        >>> row = cursor.fetchone()
        >>> print(row['home_team_id'])  # Dostęp po nazwie kolumny
    """
    path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # Umożliwia dostęp po nazwie kolumny
    return conn


def load_events(db_path=None):
    """
    Ładuje wszystkie wydarzenia posortowane wg kolejności w rally.
    
    Ta funkcja jest głównym źródłem danych dla Sequence Explorer.
    Zwraca DataFrame z wszystkimi wydarzeniami ze wszystkich meczów,
    posortowany chronologicznie.
    
    Argumenty:
        db_path: Opcjonalna ścieżka do bazy danych
        
    Zwraca:
        pandas.DataFrame z kolumnami:
        - match_id: ID meczu w bazie
        - set_number: Numer seta (1-5)
        - rally_number: Numer akcji w secie
        - id: ID wydarzenia (unikalne, auto-increment)
        - team_id: ID drużyny wykonującej akcję
        - action_type: Typ akcji (SERVE, RECEPTION, ATTACK, etc.)
        - result: Wynik akcji (POINT, ERROR, PERFECT, etc.)
        - description: Oryginalny polski opis z HTML
        - player_id: ID zawodnika (może być NULL)
        - player_name: Nazwa zawodnika (może być NULL)
        - team_name: Nazwa drużyny
        - match_external_id: ID meczu z plusliga.pl
        - season: Sezon (np. "2025/2026")
        
    Uwaga:
        Ładowanie wszystkich wydarzeń może zająć kilka sekund przy dużej bazie.
        Dla ~225k wydarzeń to ok. 2-3 sekundy.
    """
    conn = get_connection(db_path)
    
    # Zapytanie SQL z JOIN na tabelę matches aby pobrać sezon
    query = """
        SELECT e.match_id, e.set_number, e.rally_number, e.event_id as id, e.team_id, 
               e.action_type, e.result, e.description, e.player_id, e.player_name,
               e.team_name, e.match_external_id, m.season
        FROM events e
        LEFT JOIN matches m ON e.match_external_id = m.match_url_id
        ORDER BY e.match_id, e.set_number, e.rally_number, e.event_id
    """
    # LEFT JOIN - wydarzenia bez meczu (orphaned) też zostaną zwrócone
    # ORDER BY - chronologiczna kolejność: mecz -> set -> rally -> id wydarzenia
    
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


def load_rallies(db_path=None):
    """
    Ładuje wydarzenia pogrupowane po rally (akcjach).
    
    Przydatne do analizy pojedynczych akcji - np. co się dzieje
    po perfekcyjnym przyjęciu?
    
    Argumenty:
        db_path: Opcjonalna ścieżka do bazy danych
        
    Zwraca:
        pandas.DataFrameGroupBy - obiekt pogrupowany po (match_id, set_number, rally_number)
        
    Przykład:
        >>> rallies = load_rallies()
        >>> for rally_key, events_df in rallies:
        ...     match_id, set_num, rally_num = rally_key
        ...     print(f"Rally {rally_num} w secie {set_num}: {len(events_df)} wydarzeń")
    """
    events = load_events(db_path)
    # Grupowanie po unikalnych kluczach rally
    return events.groupby(['match_id', 'set_number', 'rally_number'])


def execute_query(query, params=None, db_path=None):
    """
    Wykonuje dowolne zapytanie SQL i zwraca wyniki.
    
    Przydatne do szybkich jednorazowych zapytań.
    
    Argumenty:
        query: Zapytanie SQL (string)
        params: Opcjonalne parametry dla zapytania (tuple lub dict)
        db_path: Opcjonalna ścieżka do bazy danych
        
    Zwraca:
        Lista krotek z wynikami (każda krotka = jeden wiersz)
        
    Przykład:
        >>> results = execute_query(
        ...     "SELECT name FROM teams WHERE season = ?",
        ...     params=("2025/2026",)
        ... )
        >>> for row in results:
        ...     print(row['name'])
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    # Bezpieczne wykonanie z parametrami (ochrona przed SQL injection)
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    
    results = cursor.fetchall()
    conn.close()
    return results


def ensure_court_side_column(db_path=None):
    """
    Upewnia się, że kolumna court_side istnieje w tabeli events.
    
    Ta kolumna przechowuje surowe dane o stronie boiska ('left' lub 'right')
    z widgetu plusliga.pl. Jest używana do określenia, która drużyna
    wykonała akcję, gdy nie można tego wywnioskować z numeru koszulki.
    
    Argumenty:
        db_path: Opcjonalna ścieżka do bazy danych
        
    Efekt uboczny:
        Dodaje kolumnę court_side TEXT do tabeli events jeśli nie istnieje
        
    Uwaga:
        Ta funkcja jest idempotentna - można ją wywoływać wielokrotnie
        bez ryzyka błędu.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    # Sprawdzenie czy kolumna już istnieje
    cursor.execute("PRAGMA table_info(events)")
    columns = [col[1] for col in cursor.fetchall()]  # col[1] = nazwa kolumny
    
    if 'court_side' not in columns:
        # Dodanie kolumny - ALTER TABLE jest bezpieczne dla istniejących danych
        cursor.execute("ALTER TABLE events ADD COLUMN court_side TEXT")
        conn.commit()
        print("Dodano kolumnę court_side do tabeli events")
    
    conn.close()
