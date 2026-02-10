import sqlite3
from collections import defaultdict

conn = sqlite3.connect('data/volley_fanatics.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

# Get all 2025/2026 matches with rotation data
cursor.execute("""
    SELECT DISTINCT m.match_id, 
           ht.name as home_team,
           at.name as away_team,
           m.date,
           m.result_home,
           m.result_away
    FROM matches m
    JOIN teams ht ON m.home_team_id = ht.team_id
    JOIN teams at ON m.away_team_id = at.team_id
    JOIN simple_rotations sr ON m.match_id = sr.match_id
    WHERE m.season = '2025/2026'
    ORDER BY m.date DESC
""")

matches = cursor.fetchall()

print("=" * 80)
print("ROTATION ACCURACY SUMMARY - SEASON 2025/2026")
print("=" * 80)
print()

total_matches = 0
perfect_matches = 0
high_accuracy_matches = 0  # >= 90%
good_accuracy_matches = 0   # >= 80%

match_accuracies = []

for match in matches:
    match_id = match['match_id']
    
    # Get accuracy for this match
    cursor.execute("""
        SELECT 
            COUNT(*) as total_serves,
            SUM(CASE WHEN validation = 'MATCH' THEN 1 ELSE 0 END) as correct_serves
        FROM simple_rotations
        WHERE match_id = ? AND is_serving = 1
    """, (match_id,))
    
    stats = cursor.fetchone()
    total_serves = stats['total_serves']
    correct_serves = stats['correct_serves']
    
    if total_serves > 0:
        accuracy = (correct_serves / total_serves) * 100
        match_accuracies.append({
            'id': match_id,
            'home': match['home_team'],
            'away': match['away_team'],
            'date': match['date'],
            'score': f"{match['result_home']}-{match['result_away']}",
            'accuracy': accuracy,
            'correct': correct_serves,
            'total': total_serves
        })
        
        total_matches += 1
        if accuracy == 100.0:
            perfect_matches += 1
        elif accuracy >= 90.0:
            high_accuracy_matches += 1
        elif accuracy >= 80.0:
            good_accuracy_matches += 1

# Sort by accuracy (descending)
match_accuracies.sort(key=lambda x: x['accuracy'], reverse=True)

# Print summary statistics
print(f"Total matches analyzed: {total_matches}")
print(f"Perfect accuracy (100%): {perfect_matches} matches")
print(f"High accuracy (90-99%): {high_accuracy_matches} matches")
print(f"Good accuracy (80-89%): {good_accuracy_matches} matches")
print(f"Below 80%: {total_matches - perfect_matches - high_accuracy_matches - good_accuracy_matches} matches")
print()

# Overall accuracy
total_correct = sum(m['correct'] for m in match_accuracies)
total_total = sum(m['total'] for m in match_accuracies)
overall_accuracy = (total_correct / total_total * 100) if total_total > 0 else 0

print(f"Overall accuracy: {total_correct}/{total_total} ({overall_accuracy:.1f}%)")
print()
print("=" * 80)
print("MATCHES BY ACCURACY")
print("=" * 80)
print()

for m in match_accuracies:
    status = "[PERFECT]" if m['accuracy'] == 100.0 else "[HIGH]   " if m['accuracy'] >= 90.0 else "[LOW]    "
    print(f"{status} Match {m['id']:5} | {m['accuracy']:5.1f}% | {m['correct']:3}/{m['total']:3} | {m['home'][:20]:20} vs {m['away'][:20]:20} | {m['score']} | {m['date']}")

conn.close()
