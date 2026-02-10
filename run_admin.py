#!/usr/bin/env python
"""
Uruchomienie panelu administracyjnego VolleyFanatics.

Ten skrypt:
1. Tworzy aplikację Flask z konfiguracją 'development'
2. Inicjalizuje domyślnego użytkownika admin (jeśli nie istnieje)
3. Uruchamia serwer deweloperski na porcie 5001

Użycie:
    python run_admin.py
    
Następnie otwórz przeglądarkę: http://localhost:5001/admin
Logowanie: admin / volleyadmin123
"""
import os
import sys

# Dodajemy katalog projektu do ścieżki Python
# aby móc importować pakiety webapp i volley
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Importy z pakietu webapp
from webapp import create_app          # Fabryka aplikacji Flask
from webapp.extensions import db       # Obiekt SQLAlchemy
from webapp.models import AdminUser    # Model użytkownika admin

# Tworzenie aplikacji Flask z konfiguracją deweloperską
# Konfiguracja 'development' włącza debug mode i hot-reload
app = create_app('development')


def init_admin():
    """
    Tworzy domyślnego użytkownika admin jeśli nie istnieje.
    
    Dane domyślne:
        - Login: admin
        - Hasło: volleyadmin123
        
    Ta funkcja jest idempotentna - można ją wywoływać wielokrotnie
    bez ryzyka tworzenia duplikatów.
    """
    # Używamy kontekstu aplikacji Flask dla dostępu do bazy danych
    with app.app_context():
        # Sprawdzamy czy użytkownik 'admin' już istnieje
        admin = AdminUser.query.filter_by(username='admin').first()
        
        if not admin:
            # Tworzymy nowego użytkownika admin
            admin = AdminUser(username='admin')
            admin.set_password('volleyadmin123')  # Hashowanie hasła
            db.session.add(admin)
            db.session.commit()
            print("Utworzono domyślnego użytkownika admin: admin / volleyadmin123")
        else:
            print("Użytkownik admin już istnieje")


# =============================================================================
# GŁÓWNY PUNKT WEJŚCIA
# =============================================================================
if __name__ == '__main__':
    # 1. Inicjalizacja użytkownika admin
    init_admin()
    
    # 2. Wyświetlenie informacji o uruchomieniu
    print("\n=== Panel Administracyjny VolleyFanatics ===")
    print("    URL:   http://localhost:5002/admin")
    print("    Login: admin / volleyadmin123\n")
    
    # 3. Uruchomienie serwera Flask
    # debug=True: automatyczne przeładowanie przy zmianach kodu
    # port=5001: unikamy konfliktu z innymi serwisami na 5000
    app.run(debug=True, port=5002)
