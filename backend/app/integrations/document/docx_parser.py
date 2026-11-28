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
            lines = [para.text.strip() for para in doc.paragraphs if para.text and para.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_cells: list[str] = []
                    seen_tc = set()
                    for cell in row.cells:
                        tc_id = id(cell._tc)
                        if tc_id in seen_tc:
                            continue
                        seen_tc.add(tc_id)
                        cell_text = " ".join((cell.text or "").split())
                        if cell_text:
                            row_cells.append(cell_text)
                    if row_cells:
                        lines.append(" | ".join(row_cells))
            return "\n".join(lines).strip()
        except Exception:
            # Handle corrupted or invalid DOCX gracefully
            return ""