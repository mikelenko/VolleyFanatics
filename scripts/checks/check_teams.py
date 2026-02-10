import sqlite3
import os

DB_PATH = os.path.join('data', 'volley_fanatics.db')

def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    players = ['T. Hoss', 'J. Jurczyk', 'A. Grozdanov', 'J. Zaleszczyk', 'F. McCarthy', 'D. Gyimah', 'M. Kufka', 'A. Brehme']
    
    print('--- Player Teams ---')
    for p in players:
        # Search by last name
        last_name = p.split()[-1]
        rows = c.execute('SELECT name, team_id FROM players WHERE name LIKE ?', (f'%{last_name}%',)).fetchall()
        print(f'{p}: {rows}')

    conn.close()

if __name__ == "__main__":
    main()
