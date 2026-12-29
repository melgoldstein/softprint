"""softprint: text as tiny, soft-edged letters that vision models misread less often."""
from .letters import Cut, PixelFace, SoftFace
from .page import Page, image_tokens, pages, set_page

__version__ = "0.1.0"
__all__ = ["Cut", "Page", "PixelFace", "SoftFace", "image_tokens", "pages", "set_page"]
