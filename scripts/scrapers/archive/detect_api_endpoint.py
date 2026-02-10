import json
import time
import sys

# Try to import selenium, if not present, script will fail with clear message
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
except ImportError:
    print("Error: Selenium library is not installed. Please run: pip install selenium")
    sys.exit(1)

# Try to import webdriver_manager for easier driver handling
try:
    from webdriver_manager.chrome import ChromeDriverManager
    HAS_WDM = True
except ImportError:
    HAS_WDM = False
    print("Warning: webdriver-manager not found. Assuming chromedriver is in PATH.")

def detect_api_endpoint(url):
    print(f"Starting Selenium to inspect: {url}")
    
    # Configure Chrome Options
    options = Options()
    # Enable Performance Logging (Network)
    options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    
    # Headless mode (optional, remove if you want to see the browser)
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--window-size=1920,1080')

    try:
        if HAS_WDM:
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
        else:
            driver = webdriver.Chrome(options=options)
            
        print("Browser started. Navigating...")
        driver.get(url)
        
        print("Waiting 10 seconds for widget to load and API calls to fire...")
        time.sleep(10)
        
        print("Retrieving performance logs...")
        logs = driver.get_log('performance')
        
        candidates = set()
        
        print(f"Analyzing {len(logs)} log entries...")
        for entry in logs:
            try:
                message_obj = json.loads(entry['message'])
                message = message_obj.get('message', {})
                
                if message.get('method') == 'Network.responseReceived':
                    response = message.get('params', {}).get('response', {})
                    resp_url = response.get('url', '')
                    mime_type = response.get('mimeType', '')
                    
                    # Filter for JSON and keywords
                    if 'application/json' in mime_type:
                        if any(kw in resp_url for kw in ['api', 'match', 'play-by-play', 'graphql']):
                            candidates.add(resp_url)
                            
            except Exception as e:
                continue

        print("\n" + "="*50)
        print("POTENTIAL API ENDPOINTS FOUND:")
        print("="*50)
        
        if candidates:
            for url in candidates:
                print(f"[FOUND] {url}")
        else:
            print("No matching API endpoints found.")
            
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        if 'driver' in locals():
            driver.quit()
            print("Browser closed.")

if __name__ == "__main__":
    # Default URL from the task
    TARGET_URL = "https://widgets.volleystation.com/play-by-play/2239305"
    detect_api_endpoint(TARGET_URL)
