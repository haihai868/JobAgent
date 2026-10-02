from app.integrations.document.base import DocumentParser
from pypdf import PdfReader


class PDFParser(DocumentParser):
    """PDF document parser extracting raw text content."""
    def __init__(self):
        super().__init__()

    def parse(self, file_path: str) -> str:
        """
        Parse text from a PDF file.
        Returns empty string if the file is unreadable, corrupted, or contains only scanned images.
        """
        try:
            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
            return text.strip()
        except Exception as e:
            # Handle unreadable/corrupted PDF gracefully
            return ""