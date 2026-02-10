import time
import json
import os
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

DEFAULT_URL = "https://widgets.volleystation.com/play-by-play/2239298"

def scrape_all_sets(url=DEFAULT_URL, output_file="match_data_dump.json"):
    print(f"Initializing Undetected Chrome Driver for URL: {url}")
    try:
        # headless=True sometimes causes issues with UC, but let's try False first (visible window)
        # If running on a server without display, this might fail, but user seems to be on Windows desktop.
        driver = uc.Chrome(headless=True, use_subprocess=True)
    except Exception as e:
        print(f"Failed to initialize driver: {e}")
        return

    all_sets_data = []

    try:
        print("Navigating to page...")
        driver.get(url)
        
        # Wait for the main widget container
        wait = WebDriverWait(driver, 30)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "vsw-app-root")))
        print("Page loaded.")
        time.sleep(5) 

        # Try to find tabs
        try:
            tabs_component = driver.find_element(By.TAG_NAME, "vsw-tabs-new-play-by-play")
            tabs = tabs_component.find_elements(By.CLASS_NAME, "switch-item")
            print(f"Found {len(tabs)} tabs using Strategy 1.")
        except Exception as e:
            print(f"Strategy 1 failed: {e}")
            tabs = []

        if not tabs:
            print("Trying Strategy 2 (XPath)...")
            xpath = "/html/body/vsw-app-root/vsw-play-by-play-new-widget/div/div/div[2]/div[2]/vsw-tabs-new-play-by-play/div/div"
            try:
                container = driver.find_element(By.XPATH, xpath)
                tabs = container.find_elements(By.XPATH, "./div") 
                print(f"Found {len(tabs)} tabs using Strategy 2.")
            except Exception as e:
                print(f"Strategy 2 failed: {e}")

        if not tabs:
            print("No tabs found! Aborting.")
            return

        for i in range(len(tabs)):
            print(f"\n--- Processing Set {i+1} ---")
            
            # Re-find tabs
            try:
                tabs_component = driver.find_element(By.TAG_NAME, "vsw-tabs-new-play-by-play")
                current_tabs = tabs_component.find_elements(By.CLASS_NAME, "switch-item")
                
                if not current_tabs:
                     xpath = "/html/body/vsw-app-root/vsw-play-by-play-new-widget/div/div/div[2]/div[2]/vsw-tabs-new-play-by-play/div/div"
                     container = driver.find_element(By.XPATH, xpath)
                     current_tabs = container.find_elements(By.XPATH, "./div")
                
                if i >= len(current_tabs):
                    print("Tab index out of range")
                    continue

                tab = current_tabs[i]
                label = tab.text.strip()
                print(f"Clicking tab: {label}")
                
                driver.execute_script("arguments[0].click();", tab)
                time.sleep(3) 
                
                widget_html = driver.find_element(By.TAG_NAME, "vsw-play-by-play-new-widget").get_attribute('outerHTML')
                
                all_sets_data.append({
                    'set_index': i + 1,
                    'label': label,
                    'html': widget_html
                })
                print(f"Captured {len(widget_html)} bytes.")

            except Exception as e:
                print(f"Error processing set {i+1}: {e}")

    except Exception as e:
        print(f"Global error: {e}")
    finally:
        try:
            driver.quit()
        except: pass

    if all_sets_data:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_sets_data, f, ensure_ascii=False, indent=2)
        print(f"\nSaved data for {len(all_sets_data)} sets to {output_file}")
    else:
        print("No data saved.")

if __name__ == "__main__":
    scrape_all_sets()
