from app.integrations.document.base import DocumentParser
from docx import Document


class DocxParser(DocumentParser):
    """DOCX document parser extracting plain text content."""
    def __init__(self):
        super().__init__()

    def parse(self, file_path: str) -> str:
        """
        Parse text from a DOCX file.
        Returns empty string if the file is corrupted or cannot be read.
        """
        try:
            doc = Document(file_path)
            text = ""
            for para in doc.paragraphs:
                if para.text:
                    text += para.text + "\n"
            return text.strip()
        except Exception as e:
            # Handle corrupted or invalid DOCX gracefully
            return ""