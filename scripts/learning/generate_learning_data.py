
import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
import os

def generate_data(num_rows=200):
    # Setup data
    regions = ['Północ', 'Południe', 'Wschód', 'Zachód', 'Centrum']
    categories = {
        'Elektronika': ['Laptop', 'Smartfon', 'Tablet', 'Słuchawki', 'Monitor'],
        'Biuro': ['Biurko', 'Fotel biurowy', 'Lampa', 'Organizer', 'Tablica'],
        'Akcesoria': ['Myszka', 'Klawiatura', 'Kabel HDMI', 'Podkładka', 'Hub USB']
    }
    
    data = []
    start_date = datetime(2025, 1, 1)
    
    for _ in range(num_rows):
        date = start_date + timedelta(days=random.randint(0, 364))
        region = random.choice(regions)
        category = random.choice(list(categories.keys()))
        product = random.choice(categories[category])
        
        qty = random.randint(1, 20)
        
        # Base prices
        prices = {
            'Laptop': 3500, 'Smartfon': 2000, 'Tablet': 1200, 'Słuchawki': 300, 'Monitor': 900,
            'Biurko': 800, 'Fotel biurowy': 600, 'Lampa': 150, 'Organizer': 50, 'Tablica': 120,
            'Myszka': 80, 'Klawiatura': 200, 'Kabel HDMI': 40, 'Podkładka': 30, 'Hub USB': 90
        }
        
        price = prices[product]
        # Add some random variation to price
        final_price = round(price * random.uniform(0.9, 1.1), 2)
        
        data.append({
            'Data': date,
            'Region': region,
            'Kategoria': category,
            'Produkt': product,
            'Ilość': qty,
            'Cena Jednostkowa': final_price,
            'Wartość Sprzedaży': round(qty * final_price, 2)
        })
    
    return pd.DataFrame(data)

def main():
    try:
        df = generate_data(500)
        
        output_dir = r"C:\Users\micha\Desktop\Nauka Kościoły"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            
        output_file = os.path.join(output_dir, "sprzedaz_2025.xlsx")
        
        # Sort by date
        df = df.sort_values('Data')
        
        # Saving
        print(f"Zapisywanie pliku do: {output_file}")
        df.to_excel(output_file, index=False, sheet_name='Sprzedaż 2025')
        print("Gotowe!")
        
    except Exception as e:
        print(f"Wystąpił błąd: {e}")

if __name__ == "__main__":
    main()
