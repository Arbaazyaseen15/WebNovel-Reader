"""Project Gutenberg adapter supporting ebook pages and single-file HTML editions."""

from dataclasses import dataclass
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.core.security import SafeHttpFetcher, UnsafeURLError, validate_url
from app.schemas.scrape import ChapterContent, ChapterSummary, NovelMetadata
from app.scrapers.base import BaseScraperAdapter, ChapterNotFoundError, ScraperError

EBOOK_PAGE_RE = re.compile(r"^/ebooks/(\d+)/?$")
EBOOK_HTML_RE = re.compile(r"^/ebooks/(\d+)\.html(?:\.images|\.noimages)?/?$")
CACHE_HTML_RE = re.compile(r"^/cache/epub/(\d+)/pg\1(?:-images)?\.html?$")
FILES_HTML_RE = re.compile(r"^/files/(\d+)/\1-h/\1-h\.htm(?:l)?$")

CHAPTER_HEADING_RE = re.compile(
    r"^(chapter|book|part|letter|epilogue|prologue|appendix)\b",
    re.IGNORECASE,
)
PAGE_MARKER_RE = re.compile(r"^\{[ivxlcdm\d]+\}$", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"\s+")
STOP_MARKERS = (
    "*** end of the project gutenberg ebook",
    "end of the project gutenberg ebook",
)
STRIP_TAGS = ("script", "style", "noscript", "iframe", "object", "embed", "svg")


@dataclass(frozen=True)
class _ParsedChapterNode:
    anchor_id: str
    title: str
    heading_tag: Tag
    chapter_number: int


def _clean_text(raw: str) -> str:
    return WHITESPACE_RE.sub(" ", raw).strip()


def _extract_book_id(url: str) -> str | None:
    parsed = urlparse(url)
    path = parsed.path
    for pattern in (EBOOK_PAGE_RE, EBOOK_HTML_RE, CACHE_HTML_RE, FILES_HTML_RE):
        match = pattern.match(path)
        if match:
            return match.group(1)
    return None


def _slugify_anchor(text: str, fallback_index: int) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")
    return slug or f"chapter-{fallback_index}"


class GutenbergAdapter(BaseScraperAdapter):
    """Adapter for publicly accessible books on Project Gutenberg (gutenberg.org)."""

    site_name = "gutenberg"
    display_name = "Project Gutenberg"
    supported_domains = ("www.gutenberg.org", "gutenberg.org")
    example_url = "https://www.gutenberg.org/ebooks/1342"

    def __init__(self, fetcher: SafeHttpFetcher) -> None:
        super().__init__(fetcher)

    def can_handle(self, url: str) -> bool:
        try:
            _, hostname, _ = validate_url(url, allowed_domains=self.supported_domains)
        except UnsafeURLError:
            return False
        if hostname not in self.supported_domains:
            return False
        return _extract_book_id(url) is not None

    def is_chapter_url(self, url: str) -> bool:
        if not self.can_handle(url):
            return False
        parsed = urlparse(url)
        return bool(parsed.fragment.strip())

    def _canonical_ebook_url(self, book_id: str) -> str:
        return f"https://www.gutenberg.org/ebooks/{book_id}"

    def _default_html_book_url(self, book_id: str) -> str:
        return f"https://www.gutenberg.org/ebooks/{book_id}.html.images"

    def _parse_metadata_soup(self, soup: BeautifulSoup, source_url: str) -> NovelMetadata:
        title: str | None = None
        author: str | None = None
        language: str | None = None
        description: str | None = None
        cover_url: str | None = None

        bib = soup.select_one("table.bibrec")
        if bib:
            for row in bib.select("tr"):
                th = row.find("th")
                td = row.find("td")
                if not th or not td:
                    continue
                label = _clean_text(th.get_text(" ")).lower()
                value = _clean_text(td.get_text(" "))
                if label == "title" and not title and value:
                    title = value
                elif label == "author" and not author and value:
                    author = value
                elif label == "language" and not language and value:
                    language = value
                elif label == "summary" and not description and value:
                    description = value

        if not title:
            h1 = soup.find("h1")
            if h1:
                h1_text = _clean_text(h1.get_text(" "))
                if " by " in h1_text:
                    title_part, author_part = h1_text.rsplit(" by ", 1)
                    title = title_part.strip() or h1_text
                    if not author:
                        author = author_part.strip() or None
                else:
                    title = h1_text

        if not title and soup.title:
            raw_title = _clean_text(soup.title.get_text(" "))
            title = raw_title.split("|")[0].strip()

        if not title:
            raise ScraperError("Could not extract a title from the Project Gutenberg page.")

        if not description:
            meta_desc = soup.select_one('meta[name="description"], meta[property="og:description"]')
            if meta_desc and meta_desc.get("content"):
                description = _clean_text(str(meta_desc["content"]))

        cover_el = soup.select_one("img.cover-art")
        raw_cover = None
        if cover_el and cover_el.get("src"):
            raw_cover = urljoin(source_url, str(cover_el["src"]))
        else:
            og_image = soup.select_one('meta[property="og:image"]')
            if og_image and og_image.get("content"):
                raw_cover = urljoin(source_url, str(og_image["content"]))

        if raw_cover:
            try:
                validate_url(raw_cover, allowed_domains=self.supported_domains)
                cover_url = raw_cover
            except UnsafeURLError:
                cover_url = None

        return NovelMetadata(
            title=title,
            author=author,
            description=description,
            cover_url=cover_url,
            source_url=source_url,
            site=self.site_name,
            language=language,
        )

    def extract_novel_metadata(self, url: str) -> NovelMetadata:
        book_id = _extract_book_id(url)
        if not book_id:
            raise ScraperError("Unrecognized Project Gutenberg URL.")

        ebook_url = self._canonical_ebook_url(book_id)
        page = self.fetcher.fetch_html(ebook_url)
        soup = BeautifulSoup(page.text(), "html.parser")
        return self._parse_metadata_soup(soup, source_url=ebook_url)

    def _clean_heading_text(self, heading: Tag) -> str:
        """Extract clean chapter heading text without decorative captions or images."""
        clone = BeautifulSoup(str(heading), "html.parser").find(heading.name)
        if clone is None:
            return _clean_text(heading.get_text(" "))

        for el in clone.select("span.caption, span.pagenum, img, script, style"):
            el.decompose()
        for br in clone.find_all("br"):
            br.replace_with(" ")
        title = _clean_text(clone.get_text(" "))
        # Fix missing space seen in some Project Gutenberg headings (e.g. "CHAPTERXXVII.")
        title = re.sub(r"^(chapter|book|part|letter)([ivxlcdm\d]+)\b", r"\1 \2", title, flags=re.IGNORECASE)
        return title

    def _discover_chapters(self, soup: BeautifulSoup) -> list[_ParsedChapterNode]:
        """Find ordered chapter heading nodes within a Gutenberg HTML book."""
        for bad in soup.find_all(STRIP_TAGS):
            bad.decompose()

        chapters: list[_ParsedChapterNode] = []
        seen_anchors: set[str] = set()

        # Strategy 1: explicit <div class="chapter"> blocks (common in modern PG editions)
        div_chapters = soup.select("div.chapter")
        if div_chapters:
            for idx, div in enumerate(div_chapters, start=1):
                heading = div.find(["h2", "h3", "h1"])
                if not heading:
                    continue
                if heading.get("id") in {"pg-header-heading", "pg-footer-heading"}:
                    continue
                title = self._clean_heading_text(heading)
                if not title or PAGE_MARKER_RE.match(title):
                    continue
                anchor_tag = heading.find("a", id=True) or div.find("a", id=True)
                anchor_id = (
                    str(heading.get("id"))
                    if heading.get("id")
                    else str(anchor_tag.get("id"))
                    if anchor_tag and anchor_tag.get("id")
                    else str(div.get("id"))
                    if div.get("id")
                    else _slugify_anchor(title, idx)
                )
                if anchor_id in seen_anchors:
                    continue
                seen_anchors.add(anchor_id)
                chapters.append(
                    _ParsedChapterNode(
                        anchor_id=anchor_id,
                        title=title,
                        heading_tag=heading,
                        chapter_number=len(chapters) + 1,
                    )
                )
            if chapters:
                return chapters

        # Strategy 2: <h2> / <h3> chapter headings (e.g., Pride and Prejudice #1342)
        for idx, heading in enumerate(soup.find_all(["h2", "h3"]), start=1):
            if heading.find_parent(id="pg-header") or heading.find_parent(id="pg-footer"):
                continue
            heading_id = str(heading.get("id") or "")
            if heading_id in {"pg-header-heading", "pg-footer-heading"}:
                continue

            title = self._clean_heading_text(heading)
            if not title or PAGE_MARKER_RE.match(title):
                continue
            if not CHAPTER_HEADING_RE.match(title):
                continue

            inner_anchor = heading.find("a", id=True) or heading.find("a", attrs={"name": True})
            anchor_id = (
                heading_id
                or (str(inner_anchor.get("id") or inner_anchor.get("name")) if inner_anchor else "")
                or _slugify_anchor(title, idx)
            )
            if anchor_id in seen_anchors:
                continue
            seen_anchors.add(anchor_id)
            chapters.append(
                _ParsedChapterNode(
                    anchor_id=anchor_id,
                    title=title,
                    heading_tag=heading,
                    chapter_number=len(chapters) + 1,
                )
            )

        return chapters

    def _fetch_book_html(self, url: str) -> tuple[str, str, BeautifulSoup]:
        book_id = _extract_book_id(url)
        if not book_id:
            raise ScraperError("Unrecognized Project Gutenberg URL.")

        parsed = urlparse(url)
        target_url = (
            url.split("#", 1)[0]
            if CACHE_HTML_RE.match(parsed.path) or FILES_HTML_RE.match(parsed.path)
            else self._default_html_book_url(book_id)
        )
        page = self.fetcher.fetch_html(target_url)
        soup = BeautifulSoup(page.text(), "html.parser")
        return book_id, page.url, soup

    def _extract_paragraph_text(self, tag: Tag) -> str:
        """Convert a paragraph tag to clean plain text while preserving drop-cap alt letters."""
        clone = BeautifulSoup(str(tag), "html.parser").find(tag.name)
        if clone is None:
            return _clean_text(tag.get_text(" "))

        for bad in clone.find_all(STRIP_TAGS):
            bad.decompose()

        for pagenum in clone.select("span.pagenum"):
            pagenum.decompose()

        for img in clone.find_all("img"):
            alt = str(img.get("alt") or "").strip()
            in_dropcap = img.find_parent(class_="letra") is not None
            if alt and (in_dropcap or len(alt) == 1):
                img.replace_with(alt)
            else:
                img.decompose()

        for br in clone.find_all("br"):
            br.replace_with(" ")

        return _clean_text(clone.get_text(""))

    def _extract_book_title(self, soup: BeautifulSoup) -> str | None:
        if soup.title:
            return _clean_text(soup.title.get_text(" ")).split("|")[0].strip() or None
        h1 = soup.find("h1")
        return _clean_text(h1.get_text(" ")) if h1 else None

    def _collect_chapter_paragraphs(
        self,
        chapter: _ParsedChapterNode,
        next_chapter: _ParsedChapterNode | None,
    ) -> list[str]:
        paragraphs: list[str] = []
        stop_heading = next_chapter.heading_tag if next_chapter else None

        current = chapter.heading_tag.find_next_sibling()
        while current is not None:
            if not isinstance(current, Tag):
                current = current.next_sibling
                continue

            if current is stop_heading:
                break
            if current.get("id") == "pg-footer" or "pg-boilerplate" in (current.get("class") or []):
                break
            if current.name in {"footer"}:
                break
            if stop_heading and current.find(lambda t: t is stop_heading):
                break

            if current.name in {"p", "blockquote"}:
                text = self._extract_paragraph_text(current)
                lowered = text.lower()
                if any(marker in lowered for marker in STOP_MARKERS):
                    break
                if text:
                    paragraphs.append(text)
            elif current.name in {"div", "section"} and "chapter" not in (current.get("class") or []):
                for sub in current.find_all("p"):
                    text = self._extract_paragraph_text(sub)
                    lowered = text.lower()
                    if any(marker in lowered for marker in STOP_MARKERS):
                        return paragraphs
                    if text:
                        paragraphs.append(text)

            current = current.next_sibling

        return paragraphs

    def extract_chapter_list(self, url: str) -> list[ChapterSummary]:
        _, final_book_url, soup = self._fetch_book_html(url)
        chapters = self._discover_chapters(soup)
        if not chapters:
            raise ScraperError("No chapters could be discovered in this Project Gutenberg HTML edition.")

        return [
            ChapterSummary(
                chapter_number=ch.chapter_number,
                title=ch.title,
                source_url=f"{final_book_url}#{ch.anchor_id}",
            )
            for ch in chapters
        ]

    def extract_chapter_content(self, url: str) -> ChapterContent:
        book_id, final_book_url, soup = self._fetch_book_html(url)
        chapters = self._discover_chapters(soup)
        if not chapters:
            raise ScraperError("No chapters could be discovered in this Project Gutenberg HTML edition.")

        requested_anchor = urlparse(url).fragment.strip()
        target_index = 0
        if requested_anchor:
            matches = [
                idx
                for idx, ch in enumerate(chapters)
                if ch.anchor_id.lower() == requested_anchor.lower()
            ]
            if not matches:
                raise ChapterNotFoundError(
                    f"Chapter anchor '{requested_anchor}' was not found in this book."
                )
            target_index = matches[0]

        current = chapters[target_index]
        next_chapter = chapters[target_index + 1] if target_index + 1 < len(chapters) else None
        prev_chapter = chapters[target_index - 1] if target_index > 0 else None

        paragraphs = self._collect_chapter_paragraphs(current, next_chapter)
        if not paragraphs:
            raise ScraperError(f"Chapter '{current.title}' contained no readable text.")

        return ChapterContent(
            title=current.title,
            source_url=f"{final_book_url}#{current.anchor_id}",
            novel_title=self._extract_book_title(soup),
            novel_source_url=self._canonical_ebook_url(book_id),
            chapter_number=current.chapter_number,
            paragraphs=paragraphs,
            content="\n\n".join(paragraphs),
            prev_chapter_url=(
                f"{final_book_url}#{prev_chapter.anchor_id}" if prev_chapter else None
            ),
            next_chapter_url=(
                f"{final_book_url}#{next_chapter.anchor_id}" if next_chapter else None
            ),
        )
