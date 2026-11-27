"""
BTS Schedule P-1(a) fetcher.
Downloads monthly carrier employment data from TranStats.
"""
import requests
import io
import zipfile
import time
from bs4 import BeautifulSoup
from pathlib import Path
from typing import Optional
from datetime import datetime


def fetch_bts_p1a(output_path: Optional[Path] = None, timeout: int = 300, retries: int = 4) -> Path:
    """
    Fetch BTS Schedule P-1(a) EMPFTE data.
    
    The form is fragile ASP.NET with session state. Any change in structure
    should trigger a source-break alert.
    
    Args:
        output_path: Where to save the CSV (default: data/snapshots/p1a_YYYYMMDD.csv)
        timeout: Request timeout in seconds
        retries: Number of retry attempts on network failure
    
    Returns:
        Path to the downloaded CSV file
    
    Raises:
        RuntimeError: If download fails or returns unexpected format
    """
    gnoyr = 'GEF'
    qo = 'Nv4+Pn44vr4+Sv0n0pvny'  # rot13 of the QO parameter
    url = f"https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ={gnoyr}&QO_fu146_anzr={qo}"
    
    if output_path is None:
        output_dir = Path(__file__).parent.parent / 'data' / 'snapshots'
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f'p1a_{datetime.now().strftime("%Y%m%d")}.csv'
    
    session = requests.Session()
    session.headers['User-Agent'] = 'V1Report/1.0 (Pilot Hiring Data; derek.farmer@logifi.io)'
    
    last_error = None
    
    for attempt in range(retries):
        try:
            # Step 1: GET the form to retrieve hidden fields and session state
            print(f"BTS P-1(a): Fetching form (attempt {attempt + 1}/{retries})...")
            r = session.get(url, timeout=60)
            r.raise_for_status()
            
            soup = BeautifulSoup(r.text, 'lxml')
            
            # Extract all hidden fields (ASP.NET viewstate, etc.)
            data = {}
            for inp in soup.find_all('input', type='hidden'):
                name = inp.get('name')
                if name:
                    data[name] = inp.get('value', '')
            
            # Extract checked checkboxes (field selections)
            for inp in soup.find_all('input', type='checkbox'):
                if inp.get('checked') is not None or not inp['name'].startswith('chk'):
                    data[inp['name']] = 'on'
            
            # Set download parameters
            data.update({
                'cboGeography': 'All',
                'cboYear': 'All',
                'cboPeriod': 'All',
                'btnDownload': 'Download',
                'chkDownloadZip': 'on'
            })
            
            # Step 2: POST to download the zip
            print(f"BTS P-1(a): Downloading data...")
            r = session.post(url, data=data, timeout=timeout)
            r.raise_for_status()
            
            # Verify we got a zip file
            if r.content[:2] != b'PK':
                # Not a zip file - probably an error page
                error_msg = f"BTS P-1(a) returned non-zip content (Content-Type: {r.headers.get('content-type')}, size: {len(r.content)})"
                print(f"ERROR: {error_msg}")
                
                # Save error HTML for debugging
                error_path = output_path.parent / f'bts_error_{datetime.now().strftime("%Y%m%d_%H%M%S")}.html'
                error_path.write_bytes(r.content)
                print(f"Saved error page to {error_path}")
                
                raise RuntimeError(error_msg)
            
            # Step 3: Extract CSV from zip
            z = zipfile.ZipFile(io.BytesIO(r.content))
            csv_files = [n for n in z.namelist() if 'Doc' not in n and n.endswith('.csv')]
            
            if not csv_files:
                raise RuntimeError(f"No CSV found in zip. Files: {z.namelist()}")
            
            csv_data = z.read(csv_files[0])
            output_path.write_bytes(csv_data)
            
            print(f"BTS P-1(a): Downloaded {len(csv_data)} bytes to {output_path}")
            return output_path
            
        except (requests.RequestException, RuntimeError) as e:
            last_error = e
            if attempt < retries - 1:
                # Exponential backoff: 4s, 8s, 16s, 32s
                wait = 4 * (2 ** attempt)
                print(f"BTS P-1(a): Error ({e}), retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"BTS P-1(a): All retries failed.")
    
    raise RuntimeError(f"BTS P-1(a) download failed after {retries} attempts: {last_error}")


if __name__ == '__main__':
    import sys
    
    output = None
    if len(sys.argv) > 1:
        output = Path(sys.argv[1])
    
    result = fetch_bts_p1a(output)
    print(f"Success: {result}")
