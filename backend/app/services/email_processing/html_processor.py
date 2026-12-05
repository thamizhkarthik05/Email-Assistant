"""HTML processing for MailMind AI.

Converts HTML email bodies to safe, readable plain text without
executing scripts, loading external resources, or rendering active
content. Built on Python's standard-library ``html.parser`` so no
external HTML-sanitization dependency is required.

Emails are untrusted input. This module:

- Strips ``<script>`` and ``<style>`` blocks entirely.
- Never fetches remote images, stylesheets, or other external resources.
- Does not evaluate JavaScript, VBScript, or other active content.
- Runs entirely offline.
"""

from html.parser import HTMLParser
from typing import List


class _HTMLToTextParser(HTMLParser):
    """Converts HTML to plain text while stripping unsafe content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._pieces: List[str] = []
        self._skip_depth = 0  # >0 inside <script> or <style>
        self._block_level = False  # track block tags for paragraph breaks

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in ("script", "style"):
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        # Block-level tags get a paragraph break before them.
        if tag in ("p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li",
                   "tr", "blockquote", "pre", "hr"):
            self._pieces.append("\n")
        if tag == "br":
            self._pieces.append("\n")
        if tag == "hr":
            self._pieces.append("\n---\n")
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                # Record the link target inline (readable, not clickable).
                self._pieces.append(f" [{href}]")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("script", "style"):
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag in ("p", "div", "li", "tr", "blockquote", "pre"):
            self._pieces.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self._pieces.append(data)

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth > 0:
            return
        # convert_charrefs=True handles &#...; but not named entities.
        self._pieces.append(f"&{name};")

    def get_text(self) -> str:
        text = "".join(self._pieces)
        # Collapse runs of spaces/tabs but preserve newlines.
        lines = [line.strip(" \t") for line in text.split("\n")]
        # Remove fully blank lines but keep paragraph separation.
        cleaned = [line for line in lines if line.strip() != "" or line == ""]
        # Collapse 3+ consecutive newlines to 2 (paragraph break).
        result = "\n".join(cleaned)
        while "\n\n\n" in result:
            result = result.replace("\n\n\n", "\n\n")
        return result.strip()


def html_to_text(html: str) -> str:
    """Convert an HTML string to safe plain text.

    Scripts, styles, and external references are stripped. The result is
    suitable for display as the ``normalized_text_body``.
    """
    if not html:
        return ""
    parser = _HTMLToTextParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # pragma: no cover - defensive
        # Malformed HTML: return a best-effort strip of tags.
        return _strip_tags_fallback(html)
    return parser.get_text()


def _strip_tags_fallback(html: str) -> str:
    """Crude tag stripper used only if the parser fails."""
    import re

    text = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split())


def contains_script(html: str) -> bool:
    """Return True if HTML contains a script element."""
    return "<script" in html.lower()


def contains_style(html: str) -> bool:
    """Return True if HTML contains a style element."""
    return "<style" in html.lower()


def contains_external_reference(html: str) -> bool:
    """Return True if HTML references an external resource (src/href http)."""
    import re

    return bool(re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I))
