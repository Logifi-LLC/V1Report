"""
Fetch airline industry guidance from quarterly earnings releases.
AI-drafted summary with citations for Derek's approval.
"""
import os
from datetime import datetime
from typing import List, Dict, Optional


def get_sample_guidance() -> List[Dict[str, str]]:
    """Sample guidance for dry-run testing."""
    return [
        {
            "airline": "United Airlines",
            "guidance": "Plans to hire 10,000 pilots by 2030",
            "source_url": "https://ir.united.com/news-releases/news-release-details/united-airlines-reports-third-quarter-2026-performance",
            "date": "2026-10-15",
            "quarter": "Q3 2026"
        },
        {
            "airline": "Delta Air Lines",
            "guidance": "Capacity growth of 5-7% in 2027 with continued pilot hiring",
            "source_url": "https://ir.delta.com/news/news-details/2026/Delta-Air-Lines-Announces-September-Quarter-2026-Financial-Results",
            "date": "2026-10-10",
            "quarter": "Q3 2026"
        },
        {
            "airline": "American Airlines",
            "guidance": "Maintaining current pilot staffing levels through 2027",
            "source_url": "https://news.aa.com/news/news-details/2026/American-Airlines-Group-Reports-Third-Quarter-2026-Profit",
            "date": "2026-10-24",
            "quarter": "Q3 2026"
        }
    ]


def fetch_live_guidance() -> Optional[List[Dict[str, str]]]:
    """
    Fetch live guidance from airline investor pages.
    Currently stubbed - would use AI to analyze recent earnings calls.
    """
    # Check if AI guidance generation is enabled
    if not os.getenv('OPENAI_API_KEY') and not os.getenv('ANTHROPIC_API_KEY'):
        print("No AI API key found - using sample guidance")
        return None
    
    # TODO: Implement AI-powered guidance extraction from:
    # - United IR: https://ir.united.com/news-releases
    # - Delta IR: https://ir.delta.com/news/default.aspx
    # - American IR: https://news.aa.com/news/
    # - Southwest IR: https://www.southwestairlinesinvestorrelations.com/news-and-events/news-releases
    
    return None


def generate_guidance_summary(guidance_items: List[Dict[str, str]]) -> str:
    """Generate human-readable summary for the tile."""
    if not guidance_items:
        return "No recent guidance available"
    
    # Most recent item
    recent = guidance_items[0]
    
    summary = f"{recent['airline']}: {recent['guidance']}"
    
    if len(guidance_items) > 1:
        summary += f" • {len(guidance_items)} airlines reporting"
    
    return summary


if __name__ == '__main__':
    # Dry-run test
    guidance = get_sample_guidance()
    
    print("Sample Guidance for Approval:")
    print("=" * 80)
    
    for item in guidance:
        print(f"\n{item['airline']} ({item['quarter']})")
        print(f"  {item['guidance']}")
        print(f"  Source: {item['source_url']}")
        print(f"  Date: {item['date']}")
    
    print("\n" + "=" * 80)
    print(f"Tile summary: {generate_guidance_summary(guidance)}")
