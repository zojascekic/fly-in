
class MapParsingError(Exception):
    """Custom exception raised for syntax and structural
        errors during map parsing.

    Attributes:
        message (str): Explanation of the validation or parsing failure.
        line_num (int): Line number in the map file where the error occurred.
        line_content (str): Raw string content of
                            the line that caused the error.
    """
    def __init__(self, message: str, line_num: int, line_content: str = ""
                 ) -> None:
        """Initializes MapParsingError with failure details.

        Args:
            message: Explanation of the validation or parsing failure.
            line_num: Line number in the map file where the error occurred.
            line_content: Raw text of the problematic line. Defaults to "".
        """
        self.message = message
        self.line_num = line_num
        self.line_content = line_content
        super().__init__(self.message)

    def __str__(self) -> str:
        """Formats the exception into a clear, single-line error message.

        Returns:
            A formatted string containing the line number, error message,
            and raw line content if provided.
        """
        if self.line_content:
            return (f"[Line {self.line_num}] Parsing Error: {self.message} "
                    f"(Line: '{self.line_content}')")
        return f"[Line {self.line_num}] Parsing Error: {self.message}"
