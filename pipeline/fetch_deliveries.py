"""
Fetch aircraft deliveries data from Boeing quarterly earnings.
"""
import json
from datetime import datetime
from pathlib import Path

def get_deliveries_data():
    """
    Get narrowbody deliveries data.
    Currently uses Boeing 737 Q3 2026 data from earnings release.
    
    TODO: Automate quarterly fetch from Boeing investor relations.
    Airbus monthly Excel files available at airbus.com/orders-deliveries.
    """
    
    # Boeing 737 deliveries from Q3 2026 earnings (Oct 27, 2026)
    # Source: https://investors.boeing.com/investors/news/press-release-details/2026/Boeing-Reports-Third-Quarter-Results/
    deliveries_2026 = {
        'Q1': 114,  # Jan-Mar 2026
        'Q2': 129,  # Apr-Jun 2026
        'Q3': 124,  # Jul-Sep 2026
    }
    
    # 2025 comparison (from Q4 2025 earnings)
    deliveries_2025 = {
        'Q1': 105,
        'Q2': 104,
        'Q3': 121,
        'Q4': 117,
    }
    
    # Calculate trailing 12 months (Oct 2025 - Sep 2026)
    # Q4 2025 + Q1-Q3 2026
    trailing_12mo_2026 = deliveries_2025['Q4'] + sum(deliveries_2026.values())  # 117 + 367 = 484
    trailing_12mo_2025 = sum(deliveries_2025.values())  # 447
    
    yoy_change = trailing_12mo_2026 - trailing_12mo_2025
    yoy_pct = (yoy_change / trailing_12mo_2025) * 100
    
    return {
        'latest_quarter': 'Q3 2026',
        'latest_quarter_deliveries': deliveries_2026['Q3'],
        'trailing_12mo': trailing_12mo_2026,
        'trailing_12mo_prior': trailing_12mo_2025,
        'yoy_change': yoy_change,
        'yoy_pct': yoy_pct,
        'as_of': '2026-09-30',
        'source_name': 'Boeing Q3 2026 Earnings',
        'source_url': 'https://investors.boeing.com/investors/news/press-release-details/2026/Boeing-Reports-Third-Quarter-Results/',
        'notes': 'Boeing 737 narrowbody deliveries only. Excludes widebody (767/777/787). Airbus data available but not yet automated.',
        'fetched_at': datetime.now().isoformat()
    }

if __name__ == '__main__':
    data = get_deliveries_data()
    print(json.dumps(data, indent=2))
    print(f"\n✓ Boeing 737 deliveries:")
    print(f"  Q3 2026: {data['latest_quarter_deliveries']}")
    print(f"  Trailing 12mo: {data['trailing_12mo']} (vs {data['trailing_12mo_prior']} prior year)")
    print(f"  YoY: +{data['yoy_change']} (+{data['yoy_pct']:.1f}%)")
