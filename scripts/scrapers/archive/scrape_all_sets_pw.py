import json
import time
from playwright.sync_api import sync_playwright

DEFAULT_URL = "https://widgets.volleystation.com/play-by-play/2239298"

def scrape_match_data(url):
    all_sets_html = []
    
    with sync_playwright() as p:
        print("Launching browser...")
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as e:
            print(f"Error launching chromium: {e}")
            try:
                browser = p.webkit.launch(headless=True)
            except:
                try:
                    browser = p.firefox.launch(headless=True)
                except:
                    print("Could not launch any browser.")
                    return []

        page = browser.new_page()
        
        print(f"Navigating to {url}...")
        page.goto(url)
        
        print("Waiting for widget to load...")
        try:
            # Wait for the tabs to appear
            page.wait_for_selector("vsw-tabs-new-play-by-play", timeout=60000)
        except Exception as e:
            print(f"Timeout waiting for widget: {e}")
            browser.close()
            return []

        time.sleep(5) 
        
        # Find tabs
        tabs = page.locator("vsw-tabs-new-play-by-play .switch-item")
        count = tabs.count()
        print(f"Found {count} tabs.")
        
        if count == 0:
            # Try specific XPath if class selector fails
            xpath = "/html/body/vsw-app-root/vsw-play-by-play-new-widget/div/div/div[2]/div[2]/vsw-tabs-new-play-by-play/div/div/div"
            tabs = page.locator(xpath).locator("div")
            count = tabs.count()
            print(f"Found {count} tabs using XPath fallback.")

        for i in range(count):
            tab = tabs.nth(i)
            # Try to get label, if fails use index
            try:
                label = tab.locator(".label").inner_text()
            except:
                label = f"Set {i+1}"
            
            print(f"Processing Tab {i+1}: {label}")
            
            # Click
            tab.click()
            time.sleep(3) 
            
            # Extract content
            content = page.locator("vsw-play-by-play-new-widget").evaluate("el => el.outerHTML")
            
            all_sets_html.append({
                'set_index': i + 1,
                'label': label,
                'html': content
            })
            print(f"Captured HTML for {label} ({len(content)} chars)")
            
        browser.close()
        
    return all_sets_html

if __name__ == "__main__":
    data = scrape_match_data(DEFAULT_URL)
    
    if data:
        with open("match_data_dump.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Saved {len(data)} sets to match_data_dump.json")
    else:
        print("No data captured.")
