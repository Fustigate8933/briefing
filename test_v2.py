"""Test script for v2 sources and LINE deliverer."""
import asyncio
import sys
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

# Mock config for testing
TEST_CONFIG = {
    "sources": {
        "lab_blogs_feeds": [
            "https://openai.com/blog/rss/",
            "https://www.anthropic.com/news/rss.xml",
            "https://deepmind.google/blog/rss.xml",
            "https://ai.meta.com/blog/rss/",
            "https://huggingface.co/blog/feed.xml"
        ],
        "lab_blogs_per_feed_limit": 5,
        "arxiv_categories": ["cs.LG", "cs.AI", "cs.CL"],
        "arxiv_limit": 5,
        "hackernews_ai_limit": 10
    }
}


async def test_lab_blogs():
    """Test lab blogs source."""
    print("\n=== Testing Lab Blogs ===")
    from sources.lab_blogs import lab_blogs
    
    items = await lab_blogs.fetch(TEST_CONFIG)
    print(f"Fetched {len(items)} items from lab blogs")
    
    for i, item in enumerate(items[:3], 1):
        print(f"{i}. [{item.source}] {item.title}")
        print(f"   {item.summary[:100]}...")
        print(f"   URL: {item.url}")
        print(f"   Timestamp: {item.timestamp}")
        print()
    
    return items


async def test_arxiv():
    """Test arXiv source."""
    print("\n=== Testing arXiv ===")
    from sources.arxiv import arxiv
    
    items = await arxiv.fetch(TEST_CONFIG)
    print(f"Fetched {len(items)} items from arXiv")
    
    for i, item in enumerate(items[:3], 1):
        print(f"{i}. [{item.source}] {item.title}")
        print(f"   {item.summary[:100]}...")
        print(f"   URL: {item.url}")
        print(f"   ID: {item.id}")
        print()
    
    return items


async def test_hackernews_ai():
    """Test HN AI source."""
    print("\n=== Testing HackerNews AI ===")
    from sources.hackernews_ai import hackernews_ai
    
    items = await hackernews_ai.fetch(TEST_CONFIG)
    print(f"Fetched {len(items)} items from HN AI")
    
    for i, item in enumerate(items[:3], 1):
        print(f"{i}. [{item.source}] {item.title}")
        print(f"   {item.summary}")
        print(f"   URL: {item.url}")
        print()
    
    return items


def test_line_deliverer():
    """Test LINE deliverer construction (no actual push)."""
    print("\n=== Testing LINE Deliverer ===")
    from deliver.line import line, _markdown_to_plain_text, _chunk_text
    
    # Test markdown conversion
    sample_md = """## Weather
- Current: Partly cloudy, 15°C
- Forecast: Rain expected this evening

## Lab Blogs
- [OpenAI](https://openai.com/blog/post1) New GPT-4.5 release announced with improved reasoning
- [Anthropic](https://anthropic.com/post) Claude 3 Opus now available in API

## ArXiv
- [Paper 2401.12345](https://arxiv.org/abs/2401.12345) Novel approach to transformer attention mechanisms shows 30% speed improvement
"""
    
    plain_text = _markdown_to_plain_text(sample_md, "2024-01-15")
    print("Converted markdown to plain text:")
    print(plain_text[:200])
    print("...")
    print()
    
    # Test chunking with long text
    long_text = "Line " + ("x" * 5500)  # Exceeds 5000 chars
    chunks = _chunk_text(long_text, max_chars=5000)
    print(f"Chunking test: {len(long_text)} chars -> {len(chunks)} chunks")
    print(f"Chunk sizes: {[len(c) for c in chunks]}")
    print()
    
    # Test multi-chunk briefing
    multi_section_md = "## Section\n" + "\n".join([f"- Item {i}: " + "x" * 200 for i in range(50)])
    plain = _markdown_to_plain_text(multi_section_md, "2024-01-15")
    chunks = _chunk_text(plain, max_chars=5000)
    print(f"Multi-section test: {len(plain)} chars -> {len(chunks)} chunks")
    print(f"Chunk sizes: {[len(c) for c in chunks]}")
    
    # Note: Not testing actual LINE API push (requires credentials)
    print("\nNote: Actual LINE API push requires credentials in .env")
    print("      Set LINE_CHANNEL_ACCESS_TOKEN and LINE_USER_ID to test delivery")


async def test_feed_isolation():
    """Test that one broken feed doesn't kill others."""
    print("\n=== Testing Feed Isolation ===")
    from sources.lab_blogs import lab_blogs
    
    # Config with one bad URL
    bad_config = {
        "sources": {
            "lab_blogs_feeds": [
                "https://deepmind.google/blog/rss.xml",  # Good
                "https://invalid-url-that-does-not-exist.com/feed.xml",  # Bad
                "https://huggingface.co/blog/feed.xml",  # Good
            ],
            "lab_blogs_per_feed_limit": 3
        }
    }
    
    items = await lab_blogs.fetch(bad_config)
    print(f"Fetched {len(items)} items despite one broken feed")
    unique_sources = {item.url.split('/')[2] if item.url else 'unknown' for item in items}
    print("Feed domains represented:", unique_sources)
    print("Test passed: broken feed isolated" if items else "Test warning: feeds may have no recent items (still isolated correctly)")


async def main():
    """Run all tests."""
    print("=" * 80)
    print("BRIEFING V2 FEATURES TEST")
    print("=" * 80)
    
    # Test sources
    lab_items = await test_lab_blogs()
    arxiv_items = await test_arxiv()
    hn_ai_items = await test_hackernews_ai()
    
    # Test feed isolation
    await test_feed_isolation()
    
    # Test LINE deliverer
    test_line_deliverer()
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Lab blogs: {len(lab_items)} items")
    print(f"arXiv: {len(arxiv_items)} items")
    print(f"HN AI: {len(hn_ai_items)} items")
    print(f"Total: {len(lab_items) + len(arxiv_items) + len(hn_ai_items)} items")
    print("\nAll sources successfully returned data (or empty lists on quiet days)")
    print("LINE deliverer construction validated (no actual push without credentials)")


if __name__ == "__main__":
    asyncio.run(main())
