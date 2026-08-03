import os
import re
import tempfile
from typing import Any

from bs4 import BeautifulSoup

from app.ingestion.parser.base import BaseParser, ParsedDocument


class TextParser(BaseParser):
    def parse(self, content: bytes, filename: str | None = None) -> ParsedDocument:
        text = content.decode("utf-8", errors="ignore")
        return ParsedDocument(title=filename or "text", content=text, metadata={"source_type": "text"})


class HtmlParser(BaseParser):
    def parse(self, content: bytes, filename: str | None = None) -> ParsedDocument:
        text = content.decode("utf-8", errors="ignore")
        soup = BeautifulSoup(text, "html.parser")
        title_tag = soup.title.string.strip() if soup.title and soup.title.string else filename or "html"
        for script in soup(["script", "style"]):
            script.decompose()
        page_text = soup.get_text(separator="\n", strip=True)
        return ParsedDocument(title=title_tag, content=page_text, metadata={"source_type": "html"})


class DocxParser(BaseParser):
    def parse(self, content: bytes, filename: str | None = None) -> ParsedDocument:
        try:
            from docx import Document as DocxDocument
        except ImportError:
            return TextParser().parse(content, filename)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            tmp.write(content)
            temp_path = tmp.name
        try:
            doc = DocxDocument(temp_path)
            text = "\n".join(p.text for p in doc.paragraphs if p.text)
        finally:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        return ParsedDocument(title=filename or "docx", content=text, metadata={"source_type": "docx"})


class PdfParser(BaseParser):
    def parse(self, content: bytes, filename: str | None = None) -> ParsedDocument:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            return TextParser().parse(content, filename)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            temp_path = tmp.name
        try:
            reader = PdfReader(temp_path)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        finally:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        return ParsedDocument(title=filename or "pdf", content=text, metadata={"source_type": "pdf"})


class ParserFactory:
    _parsers: dict[str, type[BaseParser]] = {
        "text": TextParser,
        "markdown": TextParser,
        "html": HtmlParser,
        "htm": HtmlParser,
        "docx": DocxParser,
        "doc": DocxParser,
        "pdf": PdfParser,
    }

    @classmethod
    def get_parser(cls, source_type: str) -> BaseParser:
        source = source_type.lower()
        if source in cls._parsers:
            return cls._parsers[source]()
        return TextParser()

    @classmethod
    def get_parser_from_filename(cls, filename: str | None) -> BaseParser:
        if not filename:
            return TextParser()
        ext = os.path.splitext(filename)[1].lower().strip(".")
        return cls.get_parser(ext)
