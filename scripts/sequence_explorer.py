"""
Wyszukiwarka sekwencji wydarzeń siatkarskich (Sequence Explorer).

Ten moduł jest teraz wrapper dla volley.sequence_finder.SequenceFinder.
Zachowany dla kompatybilności wstecznej.

Przykład użycia:
    from sequence_explorer import SequenceFinder
    
    finder = SequenceFinder('data/volley_fanatics.db')
    
    # Szukaj: Serwis -> Negatywne przyjęcie
    seq = [
        {'action_type': 'SERVE'},
        {'action_type': 'RECEPTION', 'result': 'NEGATIVE'}
    ]
    matches = finder.find_sequence(seq)
    print(f"Znaleziono {len(matches)} wystąpień")
"""
import os
import sys

# Add parent directory to path for volley package access
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Re-export SequenceFinder from volley package
from volley.sequence_finder import SequenceFinder

# For backwards compatibility
__all__ = ['SequenceFinder']


# Example Usage
if __name__ == "__main__":
    DB_PATH = os.path.join(parent_dir, 'data', 'volley_fanatics.db')
    
    if os.path.exists(DB_PATH):
        finder = SequenceFinder(DB_PATH)
        
        # Example 1: Serve -> Negative Reception
        print(f"Processing Sequence: Serve -> Negative Reception")
        seq1 = [
            {'action_type': 'SERVE'},
            {'action_type': 'RECEPTION', 'result': 'NEGATIVE'}
        ]
        matches1 = finder.find_sequence(seq1)
        print(f"Found {len(matches1)} occurrences.")
        finder.analyze_next_event(matches1)
        finder.analyze_rally_winner(matches1)
        
        # Example 2: Perfect Reception -> Set -> Attack Point
        print(f"\nProcessing Sequence: Reception Perfect -> Set -> Attack Point")
        seq2 = [
            {'action_type': 'RECEPTION', 'result': 'PERFECT'},
            {'action_type': 'SET', 'team': 'same'},
            {'action_type': 'ATTACK', 'result': 'POINT', 'team': 'same'}
        ]
        matches2 = finder.find_sequence(seq2)
        print(f"Found {len(matches2)} occurrences.")
        
    else:
        print("Database not found.")
