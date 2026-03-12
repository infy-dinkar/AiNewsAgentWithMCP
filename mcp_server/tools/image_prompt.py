"""
mcp_server/tools/image_prompt.py
─────────────────────────────────
Builds a detailed image generation prompt from a finance headline.

Designed to produce dark, professional, financial-themed imagery
suitable for Stable Diffusion / HuggingFace.
"""

from core.logger import get_logger

log = get_logger("image_prompt")

# Style tokens prepended to every prompt for consistent finance aesthetics
_STYLE_PREFIX = (
    "professional financial news banner, dark business background, "
    "Bloomberg terminal aesthetic, blue and white color scheme, "
    "city skyline, stock market data overlay, "
    "photorealistic 4K render, sharp text, "
)

_STYLE_SUFFIX = (
    ", high detail, dramatic lighting, cinematic composition, "
    "no watermark, no logo"
)

# Keyword → visual element mapping to enrich prompts
_FINANCE_KEYWORDS: dict[str, str] = {
    "rate": "Federal Reserve meeting room, interest rate display",
    "inflation": "rising price graph, consumer goods",
    "stock": "stock ticker board, Wall Street trading floor",
    "market": "global financial market data screens",
    "bank": "modern bank headquarters, financial district",
    "crypto": "digital blockchain visualization, Bitcoin symbol",
    "bitcoin": "Bitcoin coin, crypto trading chart",
    "oil": "oil refinery at sunset, crude oil barrels",
    "gold": "gold bars, precious metals vault",
    "fed": "Federal Reserve building, Washington DC",
    "recession": "declining bar chart, economic downturn",
    "merger": "corporate boardroom, business handshake",
    "earnings": "corporate earnings report, quarterly results chart",
    "debt": "debt ceiling graph, government bond",
    "trade": "cargo shipping containers, global trade map",
    "dollar": "US dollar bills, currency exchange",
    "gdp": "GDP growth chart, economic data",
}


def build_image_prompt(headline: str, source: str = "") -> str:
    """
    Convert a finance headline into a rich image generation prompt.

    Args:
        headline: The generated finance headline.
        source: Optional source name for context.

    Returns:
        A detailed prompt string for image generation.
    """
    headline_lower = headline.lower()

    # Find any relevant visual enrichments based on keywords in headline
    enrichments: list[str] = []
    for keyword, visual in _FINANCE_KEYWORDS.items():
        if keyword in headline_lower:
            enrichments.append(visual)
            if len(enrichments) >= 2:  # cap at 2 enrichments
                break

    enrichment_str = ", ".join(enrichments)
    if enrichment_str:
        core_subject = f"{enrichment_str}, {headline}"
    else:
        core_subject = f"financial news concept, business scene, {headline}"

    prompt = f"{_STYLE_PREFIX}{core_subject}{_STYLE_SUFFIX}"

    log.info(f"Image prompt built ({len(prompt)} chars)")
    return prompt
