
import re

def extract_urls(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        # Regex for URLs
        url_pattern = r'https?://[^\s"\'<>]+'
        urls = re.findall(url_pattern, content)
        
        unique_urls = sorted(list(set(urls)))
        
        print(f"Found {len(unique_urls)} unique URLs:")
        for url in unique_urls:
            print(url)
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    extract_urls('VolleyStationWidget.html')
