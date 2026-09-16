
class MapParsingError(Exception):
    def __init__(self, message, line_num, line_content) -> None:
        self.message = message
        self.line_num = line_num
        self.line_content = line_content
        super().__init__(self.message)
