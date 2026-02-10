"""
Moduł parsowania opisów wydarzeń siatkówki.
Jedyne źródło prawdy (Single Source of Truth) dla logiki klasyfikacji akcji.

Ten moduł jest używany przez wszystkie scrapery i parsery do mapowania
polskich opisów na ustandaryzowane typy akcji i wyniki.
"""


def map_action(description):
    """
    Mapuje surowy opis tekstowy na (typ_akcji, wynik).
    
    Jest to JEDYNE ŹRÓDŁO PRAWDY dla klasyfikacji akcji.
    Wszystkie scrapery i parsery powinny używać tej funkcji.
    
    Argumenty:
        description: Surowy polski opis zdarzenia (np. "Atak zdobywa punkt")
        
    Zwraca:
        Krotka (action_type, result) - każdy może być None
        
    Przykłady:
        >>> map_action("Zagrywka")
        ('SERVE', None)
        >>> map_action("Atak zdobywa punkt")
        ('ATTACK', 'POINT')
        >>> map_action("Przyjęcie perfekcyjne")
        ('RECEPTION', 'PERFECT')
    """
    # Konwertujemy opis na małe litery dla łatwiejszego porównywania
    desc_lower = description.lower()
    action_type = None  # Typ akcji: SERVE, RECEPTION, ATTACK, BLOCK, SET, DIG, FREEBALL
    result = None       # Wynik: POINT, ERROR, PERFECT, POSITIVE, NEGATIVE, BLOCKED, etc.

    # ========== KROK 1: Sprawdzenie czy to punkt ==========
    # "Zdobywa punkt" oznacza zakończenie akcji punktem
    if 'zdobywa punkt' in desc_lower:
        result = 'POINT'
        # Określamy typ akcji, która dała punkt
        if 'atak' in desc_lower:
            action_type = 'ATTACK'          # Punkt z ataku (kill)
        elif 'blok' in desc_lower:
            action_type = 'BLOCK'           # Punkt z bloku (stuff block)
        elif 'zagrywka' in desc_lower or 'as' in desc_lower:
            action_type = 'SERVE'           # As serwisowy
    
    # ========== KROK 2: Sprawdzenie czy to błąd ==========
    # "Błąd", "aut" lub "siatka" oznaczają stratę punktu
    elif 'błąd' in desc_lower or 'aut' in desc_lower or 'siatka' in desc_lower:
        result = 'ERROR'
        # Określamy typ akcji, w której popełniono błąd
        if 'zagrywka' in desc_lower:
            action_type = 'SERVE'           # Błąd serwisu (w siatkę/aut)
        elif 'atak' in desc_lower:
            action_type = 'ATTACK'          # Błąd ataku
        elif 'przyjęcie' in desc_lower:
            action_type = 'RECEPTION'       # Błąd przyjęcia (as rywala)
    
    # ========== KROK 3: Klasyfikacja konkretnych akcji ==========
    
    # --- Serwis ---
    if 'zagrywka' in desc_lower and not action_type: 
        action_type = 'SERVE'
    
    # --- Przyjęcie ---
    elif 'przyjęcie' in desc_lower:
        if not action_type:
            action_type = 'RECEPTION'
        # Klasyfikacja jakości przyjęcia (system siatkarskiej oceny)
        if 'pozytywne' in desc_lower:
            result = 'POSITIVE'             # Dobwe przyjęcie (możliwa szybka piłka)
        elif 'negatywne' in desc_lower:
            result = 'NEGATIVE'             # Słabe przyjęcie (tylko wysoka piłka)
        elif 'perfekcyjne' in desc_lower:
            result = 'PERFECT'              # Idealne przyjęcie (wszystkie opcje gry)
        elif '3 metr' in desc_lower:
            result = '3M'                   # Przyjęcie na 3 metry (limitowane opcje)
        elif 'piłka wraca' in desc_lower:
            result = 'SLASH'                # Piłka wraca bez kontroli
    
    # --- Atak ---
    elif 'atak' in desc_lower:
        if not action_type:
            action_type = 'ATTACK'
        if 'zablokowany' in desc_lower:
            result = 'BLOCKED'              # Atak zablokowany przez rywala
    
    # --- Blok ---
    elif 'blok' in desc_lower and not action_type: 
        action_type = 'BLOCK'
    
    # --- Wystawa ---
    elif 'wystawa' in desc_lower: 
        action_type = 'SET'                 # Rozegranie piłki przez rozgrywającego
    
    # --- Obrona ---
    elif 'obrona' in desc_lower: 
        action_type = 'DIG'                 # Obrona w polu (przyjęcie ataku)
    
    # --- Freeball ---
    elif 'freeball' in desc_lower: 
        action_type = 'FREEBALL'            # Wolna piłka (łatwy atak rywala)
    
    # ========== KROK 4: Fallback dla ogólnego punktu ==========
    # Jeśli jest "zdobywa punkt" ale nie określono typu akcji
    if 'zdobywa punkt' in desc_lower and action_type is None:
        action_type = 'POINT_SCORED'        # Ogólny punkt (używane gdy HTML nie podaje szczegółów)
    
    return action_type, result


# =============================================================================
# SŁOWNIK OPCJI WYNIKÓW DLA INTERFEJSU UŻYTKOWNIKA
# =============================================================================
# Używany w dropdownach Sequence Explorer do filtrowania wydarzeń
# Format: (wartość_do_filtrowania, etykieta_wyświetlana)

RESULT_OPTIONS = {
    'SERVE': [
        ('', 'Dowolny'),                    # Brak filtra
        ('POINT', 'As'),                    # As serwisowy
        ('ERROR', 'Błąd')                   # Błąd serwisu
    ],
    'RECEPTION': [
        ('', 'Dowolne'),                    # Brak filtra
        ('PERFECT', 'Perfekcyjne (#)'),     # Notacja: #
        ('POSITIVE', 'Pozytywne (+)'),      # Notacja: +
        ('NEGATIVE', 'Negatywne (-)'),      # Notacja: -
        ('3M', '3 Metry'),                  # Przyjęcie na 3 metry
        ('SLASH', 'Slash (/)'),             # Piłka wraca do rywala
        ('ERROR', 'Błąd (=)')               # Notacja: = (as rywala)
    ],
    'ATTACK': [
        ('', 'Dowolny'),                    # Brak filtra
        ('POINT', 'Punkt (Kill)'),          # Skuteczny atak
        ('ERROR', 'Błąd'),                  # Atak w aut/siatkę
        ('BLOCKED', 'Zablokowany')          # Zablokowany przez blok
    ],
    'BLOCK': [
        ('', 'Dotknięcie'),                 # Blok pasywny
        ('POINT', 'Punkt (Stuff)'),         # Blok punktowy
        ('ERROR', 'Błąd')                   # Błąd bloku
    ],
    'SET': [('', 'Dowolna')],               # Wystawa
    'DIG': [('', 'Dowolna')],               # Obrona
    'FREEBALL': [('', 'Dowolna')],          # Freeball
    'POINT_SCORED': [('POINT', 'Punkt')]    # Ogólny punkt
}
