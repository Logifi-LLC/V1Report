"""
FRED API client for CES4348100001 (Air Transportation Employment).
"""
import requests
import time
from pathlib import Path
from typing import Optional
from datetime import datetime
import os


def fetch_fred_ces4348100001(
    api_key: Optional[str] = None,
    output_path: Optional[Path] = None,
    retries: int = 4
) -> Path:
    """
    Fetch FRED series CES4348100001 (All Employees, Air Transportation).
    
    Args:
        api_key: FRED API key (or set FRED_API_KEY env var)
        output_path: Where to save the JSON (default: data/snapshots/fred_YYYYMMDD.json)
        retries: Number of retry attempts on network failure
    
    Returns:
        Path to the downloaded JSON file
    
    Raises:
        ValueError: If API key is not provided
        RuntimeError: If download fails
    """
    if api_key is None:
        api_key = os.environ.get('FRED_API_KEY')
    
    if not api_key:
        raise ValueError("FRED API key required. Set FRED_API_KEY env var or pass api_key parameter.")
    
    if output_path is None:
        output_dir = Path(__file__).parent.parent / 'data' / 'snapshots'
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f'fred_{datetime.now().strftime("%Y%m%d")}.json'
    
    series_id = 'CES4348100001'
    url = 'https://api.stlouisfed.org/fred/series/observations'
    
    params = {
        'series_id': series_id,
        'api_key': api_key,
        'file_type': 'json',
        'sort_order': 'asc'
    }
    
    last_error = None
    
    for attempt in range(retries):
        try:
            print(f"FRED: Fetching {series_id} (attempt {attempt + 1}/{retries})...")
            
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            
            data = r.json()
            
            # Validate response structure
            if 'observations' not in data:
                raise RuntimeError(f"Unexpected FRED response structure: {list(data.keys())}")
            
            observations = data['observations']
            if not observations:
                raise RuntimeError("FRED returned empty observations list")
            
            # Write to file
            import json
            output_path.write_text(json.dumps(data, indent=2))
            
            print(f"FRED: Downloaded {len(observations)} observations to {output_path}")
            print(f"FRED: Latest observation: {observations[-1]['date']} = {observations[-1]['value']}")
            
            return output_path
            
        except (requests.RequestException, RuntimeError, KeyError) as e:
            last_error = e
            if attempt < retries - 1:
                # Exponential backoff: 4s, 8s, 16s, 32s
                wait = 4 * (2 ** attempt)
                print(f"FRED: Error ({e}), retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"FRED: All retries failed.")
    
    raise RuntimeError(f"FRED download failed after {retries} attempts: {last_error}")


def parse_fred_json(json_path: Path) -> dict:
    """
    Parse FRED JSON response into a simple dict.
    
    Args:
        json_path: Path to FRED JSON file
    
    Returns:
        Dict with 'series_id', 'last_updated', and 'observations' (list of {date, value})
    """
    import json
    
    data = json.loads(json_path.read_text())
    
    observations = []
    for obs in data['observations']:
        try:
            value = float(obs['value'])
        except (ValueError, TypeError):
            value = None  # Handle '.' for missing values
        
        observations.append({
            'date': obs['date'],
            'value': value
        })
    
    return {
        'series_id': data.get('series_id', 'CES4348100001'),
        'last_updated': data.get('last_updated'),
        'observations': observations
    }


if __name__ == '__main__':
    import sys
    
    api_key = sys.argv[1] if len(sys.argv) > 1 else None
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    
    result = fetch_fred_ces4348100001(api_key, output)
    print(f"Success: {result}")
    
    # Parse and show latest
    parsed = parse_fred_json(result)
    print(f"Latest: {parsed['observations'][-1]}")
