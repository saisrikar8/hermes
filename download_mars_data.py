import os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

def fetch_file_links(base_url):
    """Fetch all file and folder links from a given PDS directory URL."""
    try:
        response = requests.get(base_url, timeout=10)
        response.raise_for_status()
    except Exception as e:
        print(f"⚠️ Could not access {base_url}: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    links = []
    for link in soup.find_all('a'):
        href = link.get('href')
        if href and href not in ['../', '/']:
            links.append(href)
    return links

def download_file(url, save_path):
    if os.path.exists(save_path):
        print(f"✅ Already downloaded: {save_path}")
        return
    try:
        r = requests.get(url, stream=True, timeout=30)
        r.raise_for_status()
        print(f"Saving to: {save_path}")
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, 'wb') as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"⬇️ Downloaded: {save_path}")
    except Exception as e:
        print(f"❌ Failed to download {url}: {e}")

def recursive_download(base_url, local_dir, file_extensions=None):
    """
    Recursively download files from base_url into local_dir.
    Only download files with extensions in file_extensions if provided.
    """
    print(f"🌐 Crawling: {base_url}")
    links = fetch_file_links(base_url)
    for link in links[1:]:
        if link.endswith('/'):
            # It's a directory, recurse into it, but DON'T append the directory name to local_dir
            recursive_download(urljoin(base_url, link), local_dir, file_extensions)
        else:
            if file_extensions:
                if not any(link.lower().endswith(ext) for ext in file_extensions):
                    continue
            file_url = urljoin(base_url, link)
            # Save all files directly inside local_dir with just the filename
            filename = os.path.basename(link)
            save_path = os.path.join(local_dir, filename)
            download_file(file_url, save_path)

def main():
    # Base URLs for MER Spirit and Opportunity radio data (UHF Doppler) and ODF
    base_urls = [
        # MER Opportunity (MER2) UHF Doppler data folder
        "https://pds-geosciences.wustl.edu/mer/mer2-m-rss-1-edr-v1/mer2rs_0002/uhf/",
        # MER Opportunity ODF folder
        "https://pds-geosciences.wustl.edu/mer/mer2-m-rss-1-edr-v1/mer2rs_0002/odf/",

        # MER Spirit (MER1) UHF Doppler data folder
        "https://pds-geosciences.wustl.edu/mer/mer1-m-rss-1-edr-v1/mer1rs_0002/uhf/",
        # MER Spirit ODF folder
        "https://pds-geosciences.wustl.edu/mer/mer1-m-rss-1-edr-v1/mer1rs_0002/odf/",
    ]

    file_extensions = ['.tab', '.lbl', '.dat', '.txt', '.csv']

    base_save_dir = "mars_data"

    for url in base_urls:
        # Determine folder by last folder in URL: 'uhf' or 'odf'
        folder = url.rstrip('/').split('/')[-1]
        local_folder = os.path.join(base_save_dir, folder)
        recursive_download(url, local_folder, file_extensions)

if __name__ == "__main__":
    main()
