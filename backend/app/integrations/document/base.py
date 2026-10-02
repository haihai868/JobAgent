from abc import ABC, abstractmethod


class DocumentParser(ABC):
    """Abstract base class for document parsers."""
    def __init__(self):
        pass

    @abstractmethod
    def parse(self, file_path: str) -> str:
        """Parse document file and return plain text content."""
        raise NotImplementedError