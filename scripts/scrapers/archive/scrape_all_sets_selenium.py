import sys
import os
import time
import argparse
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import bs4

# Add current directory to sys.path to allow importing sibling modules if running as script
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

try:
    import scrape_widget
except ImportError:
    # Fallback if running from root
    from scripts.scrapers import scrape_widget

# Default Widget URL
DEFAULT_URL = "https://widgets.volleystation.com/play-by-play/2239299"

def setup_driver():
    """Sets up the Selenium WebDriver."""
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless') # Run in headless mode if desired
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    # Check for local chromedriver in bin/
    bin_driver = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'bin', 'chromedriver.exe')
    if os.path.exists(bin_driver):
        service = Service(bin_driver)
    else:
        service = Service(ChromeDriverManager().install())
        
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def scrape_sets(url):
    driver = setup_driver()
    all_events = []
    match_info = None
    
    try:
        print(f"Navigating to {url}...")
        driver.get(url)
        
        # Wait for the main container to load
        wait = WebDriverWait(driver, 15)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-tabs-new-play-by-play")))
        
        # Find all set tabs
        tabs_container_selector = "vsw-tabs-new-play-by-play div.set-tabs div.switch"
        tab_item_selector = "div.switch-item"
        
        tabs_container = driver.find_element(By.CSS_SELECTOR, tabs_container_selector)
        tabs = tabs_container.find_elements(By.CSS_SELECTOR, tab_item_selector)
        
        print(f"Found {len(tabs)} sets.")
        
        for i in range(len(tabs)):
            # Re-find tabs in each iteration to avoid StaleElementReferenceException
            tabs_container = driver.find_element(By.CSS_SELECTOR, tabs_container_selector)
            tabs = tabs_container.find_elements(By.CSS_SELECTOR, tab_item_selector)
            
            tab = tabs[i]
            label = tab.find_element(By.CSS_SELECTOR, "div.label").text
            print(f"\nProcessing {label}...")
            
            # Extract set number from label (e.g., "Set 1" -> 1)
            try:
                set_number = int(''.join(filter(str.isdigit, label)))
            except ValueError:
                print(f"Could not parse set number from '{label}', skipping.")
                continue
            
            # Click if not active
            if "active" not in tab.get_attribute("class"):
                print(f"Clicking {label}...")
                
                # 1. Wait for overlay to disappear (if any)
                try:
                    # Generic wait for any loading overlay or spinner
                    # Adjust the selector ".loading-overlay" to match the actual site if known, 
                    # otherwise this is a placeholder based on the request.
                    wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".loading-overlay")))
                except Exception:
                    # Ignore timeout if overlay doesn't appear or is already gone
                    pass

                # 2. Use JS Click to bypass potential overlays
                driver.execute_script("arguments[0].click();", tab)
                
                # Wait for content to update
                # We wait for at least one row to appear. 
                # Ideally we should wait for a specific element that indicates THIS set is loaded, 
                # but since the container is replaced, waiting for presence might be tricky if it's too fast.
                # A small sleep + wait for rows is a safe bet for this specific widget behavior.
                time.sleep(1) 
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-row-new-play-by-play")))
            else:
                print(f"{label} is already active.")
                # Ensure content is loaded even if active (initial load)
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-row-new-play-by-play")))

            # Get HTML source of the events container
            # The user mentioned div.play-by-play-container or div.events-container
            # Let's grab the whole body or a large container to be safe and let BS4 handle it
            # Using page_source is easiest to ensure we get everything
            html = driver.page_source
            soup = bs4.BeautifulSoup(html, 'html.parser')
            
            # Parse
            info, events = scrape_widget.parse_soup(soup, set_number=set_number)
            
            if info:
                # Keep the info from the last set (usually has final score) or first set
                # Logic: Update match_info if it's None, or maybe update scores if they are higher?
                # Let's just update it every time, the last one will be the final state usually.
                match_info = info
            
            if events:
                print(f"Extracted {len(events)} events from {label}.")
                all_events.extend(events)
            else:
                print(f"No events found in {label}.")
                
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        driver.quit()
        
    return match_info, all_events

def main():
    parser = argparse.ArgumentParser(description="Scrape VolleyStation widget sets.")
    parser.add_argument("url", nargs="?", default=DEFAULT_URL, help="URL of the widget")
    args = parser.parse_args()
    
    match_info, all_events = scrape_sets(args.url)
    
    if match_info and all_events:
        print("\nSaving to database...")
        scrape_widget.save_to_db(match_info, all_events)
        print("Done.")
    else:
        print("Failed to extract data.")

if __name__ == "__main__":
    main()
