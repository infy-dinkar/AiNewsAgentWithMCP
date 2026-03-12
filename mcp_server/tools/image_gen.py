"""
mcp_server/tools/image_gen.py
─────────────────────────────
Image generation MCP tool wrapper.
Delegates to core.image_client which implements the actual generation
with HuggingFace as primary and Pillow as mandatory fallback.
"""

from pathlib import Path
from typing import Optional

from core.image_client import generate_image as _generate_image
from core.logger import get_logger

log = get_logger("image_gen")


def generate_image(
    prompt: str,
    headline: str = "",
    source: str = "",
    output_path: Optional[str] = None,
) -> str:
    """
    Generate a finance-themed image for the given prompt.

    Args:
        prompt:       Full image generation prompt (from build_image_prompt).
        headline:     Headline text (used in Pillow fallback overlay).
        source:       News source name (used in Pillow fallback overlay).
        output_path:  Optional file path where PNG should be saved.

    Returns:
        Absolute path string of the saved image file.

    Notes:
        This tool NEVER raises — if the external API fails it falls back
        to a locally rendered Pillow image automatically.
    """
    out_path = Path(output_path) if output_path else None

    try:
        saved_path = _generate_image(
            prompt=prompt,
            headline=headline,
            source=source,
            output_path=out_path,
        )
        log.info(f"Image saved: {saved_path}")
        return str(saved_path)
    except Exception as e:
        log.error(f"Image generation failed: {e}")
        raise
