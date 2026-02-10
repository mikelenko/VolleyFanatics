
import time
import sys
import os
import json
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def scrape_match_data(url):
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('--disable-gpu')
    options.add_argument('--remote-debugging-port=9222') # Often helps with headless
    
    print("Initializing Chrome Driver...")
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    all_sets_html = []
    
    try:
        print(f"Navigating to {url}...")
        driver.get(url)
        
        wait = WebDriverWait(driver, 30)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "vsw-app-root")))
        print("Widget loaded.")
        time.sleep(5)
        
        # Find all set tabs
        tabs_container_xpath = "/html/body/vsw-app-root/vsw-play-by-play-new-widget/div/div/div[2]/div[2]/vsw-tabs-new-play-by-play/div/div"
        tabs = driver.find_elements(By.XPATH, f"{tabs_container_xpath}/div/div[contains(@class, 'switch-item')]")
        
        print(f"Found {len(tabs)} potential set tabs.")
        
        for i, tab in enumerate(tabs):
            try:
                tab_label = tab.find_element(By.CLASS_NAME, "label").text
                print(f"Processing Tab {i+1}: {tab_label}")
                
                # Click the tab
                driver.execute_script("arguments[0].click();", tab)
                time.sleep(5) # Wait for content load
                
                # Extract content
                widget_content = driver.find_element(By.TAG_NAME, "vsw-play-by-play-new-widget").get_attribute('outerHTML')
                all_sets_html.append({
                    'set_index': i + 1,
                    'label': tab_label,
                    'html': widget_content
                })
                print(f"Captured HTML for {tab_label} ({len(widget_content)} chars)")
                
            except Exception as e:
                print(f"Error processing tab {i+1}: {e}")

    except Exception as e:
        print(f"Global Error: {e}")
    finally:
        driver.quit()
        
    return all_sets_html

if __name__ == "__main__":
    URL = "https://widgets.volleystation.com/play-by-play/2239305"
    data = scrape_match_data(URL)
    
    if data:
        with open("match_data_dump.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Saved {len(data)} sets to match_data_dump.json")
    else:
        print("No data captured.")
