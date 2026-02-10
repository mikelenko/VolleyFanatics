import json
import time
import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

def get_volleystation_api_url():
    # 1. Konfiguracja: Włączamy logi wydajności (Performance) żeby widzieć ruch sieciowy
    chrome_options = Options()
    chrome_options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    
    # Ukrycie okna przeglądarki (opcjonalne - usuń ten wiersz jeśli chcesz widzieć co się dzieje)
    # chrome_options.add_argument("--headless") 

    # 2. Ścieżka do chromedriver.exe
    from webdriver_manager.chrome import ChromeDriverManager
    
    try:
        service = Service(ChromeDriverManager().install())
    except Exception:
        # Fallback to local bin if manager fails (unlikely but good to have)
        current_folder = os.getcwd()
        driver_path = os.path.join(current_folder, "bin/chromedriver.exe")
        service = Service(driver_path)

    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        # 3. Adres strony z widgetem
        # UWAGA: Podmień ten link na właściwy (z pliku .html który masz lub link online)
        target_url = "https://widgets.volleystation.com/play-by-play/2239305" 
        # Lub lokalnie: target_url = "file:///C:/Sciezka/Do/Twojego/VolleyStationWidget.html"
        
        print(f"Wchodzę na stronę: {target_url}")
        driver.get(target_url)
        
        print("Czekam 10 sekund na załadowanie danych...")
        time.sleep(10)

        # 4. Przeglądamy logi sieciowe
        logs = driver.get_log('performance')
        api_candidates = set()

        print("Analizuję ruch sieciowy...")
        for entry in logs:
            message = json.loads(entry['message'])['message']
            
            # Szukamy momentu wysłania żądania
            if message['method'] == 'Network.requestWillBeSent':
                url = message['params']['request']['url']
                
                # Filtrujemy tylko te, które wyglądają jak API z danymi meczu
                if "api" in url and ("match" in url or "play-by-play" in url):
                    api_candidates.add(url)

        print("\n" + "="*50)
        print("ZNALEZIONE ADRESY API (Skopiuj ten właściwy):")
        print("="*50)
        
        if not api_candidates:
            print("Nie znaleziono oczywistych linków API. Sprawdź czy widget się załadował.")
        
        for url in api_candidates:
            print(f"-> {url}")
            
        print("="*50)

    except Exception as e:
        print(f"Wystąpił błąd: {e}")
    finally:
        # Zamknij przeglądarkę
        driver.quit()

if __name__ == "__main__":
    get_volleystation_api_url()
