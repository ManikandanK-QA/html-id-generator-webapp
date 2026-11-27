"""HTML ID Generator engine: suggest and apply stable ``id`` attributes to HTML documents.

The engine is deliberately framework-free so it can be unit tested without a
running Flask server.
"""

from __future__ import annotations

import re
import uuid
from typing import Dict, Iterable, List, Optional

from bs4 import BeautifulSoup
from bs4.element import Tag

# Interactive elements are handled first because they are the most common
# automation targets.
PRIORITY_ELEMENTS: tuple[str, ...] = (
    "a",
    "button",
    "input",
    "select",
    "textarea",
    "form",
)

# Structural / content elements that commonly need a locator.
STRUCTURAL_ELEMENTS: tuple[str, ...] = (
    "div",
    "span",
    "section",
    "article",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "ul",
    "ol",
    "dl",
    "dt",
    "dd",
    "table",
    "tr",
    "th",
    "td",
    "header",
    "footer",
    "main",
    "nav",
    "aside",
    "img",
    "video",
    "audio",
    "iframe",
    "canvas",
    "svg",
    "mark",
    "strong",
    "em",
    "abbr",
    "code",
    "blockquote",
    "pre",
    "address",
    "label",
    "legend",
    "fieldset",
    "optgroup",
    "option",
    "progress",
    "meter",
    "datalist",
    "details",
    "summary",
    "time",
    "output",
    "b",
    "i",
    "u",
    "sub",
    "sup",
    "small",
    "cite",
    "q",
    "kbd",
    "s",
    "var",
    "del",
    "ins",
    "bdi",
    "bdo",
    "ruby",
    "rt",
    "rp",
    "wbr",
    "area",
    "map",
    "object",
    "param",
    "embed",
    "source",
    "picture",
    "track",
    "noscript",
    "template",
    "dialog",
    "slot",
)

# Ordered, de-duplicated list.  Duplicates here used to make the analyser emit
# the same element twice with two different ids.
IMPORTANT_ELEMENTS: tuple[str, ...] = tuple(
    dict.fromkeys(PRIORITY_ELEMENTS + STRUCTURAL_ELEMENTS)
)

# Container tags are skipped when they wrap an un-id'd interactive child, so the
# child receives the id instead of the wrapper.
CONTAINER_ELEMENTS: tuple[str, ...] = ("li", "div", "span", "td", "th")

MAX_ID_LENGTH = 64

_WHITESPACE = re.compile(r"\s+")
_NON_SLUG = re.compile(r"[^a-zA-Z0-9]+")


def slugify(value: str, max_length: int = 40) -> str:
    """Turn arbitrary text into a lowercase dash separated slug."""
    value = _NON_SLUG.sub("-", (value or "").strip().lower())
    value = re.sub(r"-{2,}", "-", value).strip("-")
    if len(value) > max_length:
        value = value[:max_length].rstrip("-")
    return value


def _dedupe_segments(segments: Iterable[str]) -> List[str]:
    """Remove repeated segments while keeping the original order.

    ``["input", "enter-email", "email"]`` becomes ``["input", "enter-email"]``
    so ids such as ``input-enter-email-email`` do not happen.
    """
    seen: set[str] = set()
    result: List[str] = []
    for segment in segments:
        for part in segment.split("-"):
            part = part.strip()
            if not part:
                continue
            key = part.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(part)
    return result


def generate_id(element: Tag) -> str:
    """Build a readable, unique-ish id for a BeautifulSoup tag."""
    tag_name = element.name or "element"
    parts: List[str] = [tag_name]

    text = element.get_text(separator=" ", strip=True)
    if text and len(text) <= 20:
        parts.append(slugify(text))

    if element.name == "a" and element.get("href"):
        href = str(element.get("href")).strip()
        parts.append(slugify(href[1:] if href.startswith("#") else href))

    # Order matters: the most descriptive attributes come first so the id reads
    # like ``input-enter-email`` rather than ``input-email-enter``.
    for attribute in ("name", "placeholder", "aria-label", "title", "value"):
        value = element.get(attribute)
        if value:
            parts.append(slugify(str(value)))

    if element.get("class"):
        classes = element.get("class")
        if isinstance(classes, str):
            classes = classes.split()
        parts.append(slugify(" ".join(classes)))

    # ``type`` is a weak hint, so it goes last and is dropped when duplicated.
    if element.get("type"):
        parts.append(slugify(str(element.get("type"))))

    segments = _dedupe_segments(parts)

    # Nothing meaningful was found: fall back to a short random suffix.
    if len(segments) <= 1:
        return f"{tag_name}-{uuid.uuid4().hex[:8]}"

    identifier = "-".join(segments)
    identifier = re.sub(r"-{2,}", "-", identifier).strip("-")
    if len(identifier) > MAX_ID_LENGTH:
        identifier = identifier[:MAX_ID_LENGTH].rstrip("-")
    return identifier


def element_key(element: Tag) -> str:
    """Return a stable structural key for a tag.

    The key is built from tag names plus their position among same-tag
    siblings, for example ``html/body/div:nth-of-type(2)/button:nth-of-type(1)``.
    Adding an ``id`` attribute does not change the structure, so the same key
    can be recomputed when applying suggestions.
    """
    parts: List[str] = []
    node: Optional[Tag] = element
    while node is not None and getattr(node, "name", None):
        if node.name == "[document]":
            break
        index = 1
        for sibling in node.previous_siblings:
            if getattr(sibling, "name", None) == node.name:
                index += 1
        parts.append(f"{node.name}:nth-of-type({index})")
        parent = node.parent
        node = parent if isinstance(parent, Tag) else None
    parts.reverse()
    return "/".join(parts)


def element_path(element: Tag) -> str:
    """Human readable path shown in the UI."""
    path: List[str] = []
    parent = element.parent
    while parent is not None and getattr(parent, "name", None) not in (None, "[document]"):
        if parent.get("id"):
            path.append(f"{parent.name}#{parent.get('id')}")
            break
        if parent.get("class"):
            classes = parent.get("class")
            if isinstance(classes, str):
                classes = classes.split()
            path.append(f"{parent.name}.{'.'.join(classes)}")
        else:
            path.append(parent.name)
        parent = parent.parent
    path.reverse()
    path.append(element.name or "element")
    return " > ".join(path)


def should_skip_element(element: Tag) -> bool:
    """Return True when an element already has an id or defers to a child."""
    if element.get("id") or element.get("data-testid"):
        return True

    if element.name in CONTAINER_ELEMENTS:
        for priority_tag in PRIORITY_ELEMENTS:
            for child in element.find_all(priority_tag, recursive=False):
                if not (child.get("id") or child.get("data-testid")):
                    return True
    return False


def _make_unique(base_id: str, used: Dict[str, int], taken: set[str]) -> str:
    if base_id not in taken:
        taken.add(base_id)
        used.setdefault(base_id, 0)
        return base_id

    counter = used.get(base_id, 0)
    while True:
        counter += 1
        candidate = f"{base_id}-{number_to_words(counter)}"
        if candidate not in taken:
            used[base_id] = counter
            taken.add(candidate)
            return candidate


_NUMBER_WORDS = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
)


def number_to_words(number: int) -> str:
    if 0 <= number < len(_NUMBER_WORDS):
        return _NUMBER_WORDS[number]
    return str(number)


def _build_suggestion(element: Tag, unique_id: str) -> dict:
    snippet = element.get_text(separator=" ", strip=True)[:30]
    if len(snippet) == 30:
        snippet += "..."
    return {
        "element_type": element.name,
        "content": snippet,
        "suggested_id": unique_id,
        "path": element_path(element),
        "original_html": str(element),
        "element_key": element_key(element),
    }


def analyze_html(html_content: str) -> List[dict]:
    """Analyse HTML and suggest ids for elements that do not have one."""
    soup = BeautifulSoup(html_content, "html.parser")

    existing_ids: set[str] = set()
    for element in soup.find_all(lambda tag: tag.has_attr("id")):
        existing_ids.add(str(element["id"]))

    taken: set[str] = set(existing_ids)
    used: Dict[str, int] = {}
    suggestions: List[dict] = []
    processed: set[int] = set()

    for tag_name in IMPORTANT_ELEMENTS:
        for element in soup.find_all(tag_name):
            if id(element) in processed:
                continue
            processed.add(id(element))
            if should_skip_element(element):
                continue

            base_id = generate_id(element)
            unique_id = _make_unique(base_id, used, taken)
            suggestions.append(_build_suggestion(element, unique_id))

    return suggestions


def _index_by_key(soup: BeautifulSoup) -> Dict[str, Tag]:
    index: Dict[str, Tag] = {}
    for element in soup.find_all(True):
        index.setdefault(element_key(element), element)
    return index


def apply_ids(html_content: str, id_mapping: Dict[str, str]) -> str:
    """Apply ``{element_key: new_id}`` to the document.

    Keys that are not structural keys are treated as raw HTML for backwards
    compatibility with older clients.
    """
    if not id_mapping:
        return html_content

    soup = BeautifulSoup(html_content, "html.parser")
    by_key = _index_by_key(soup)

    for key, new_id in id_mapping.items():
        new_id = str(new_id).strip()
        if not new_id:
            continue

        element = by_key.get(key)
        if element is None and "<" in key:
            element = _find_by_original_html(soup, key)

        if element is not None and not element.get("id"):
            element["id"] = new_id

    return str(soup)


def _find_by_original_html(soup: BeautifulSoup, original_html: str) -> Optional[Tag]:
    try:
        fragment = BeautifulSoup(original_html, "html.parser")
        original = fragment.contents[0] if fragment.contents else None
    except Exception:  # pragma: no cover - defensive
        return None

    if not isinstance(original, Tag):
        return None

    for element in soup.find_all(original.name, attrs=original.attrs):
        if str(element) == original_html and not element.get("id"):
            return element
    return None
