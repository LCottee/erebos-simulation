"""The error raised when game content under `content/` cannot be loaded."""


class ContentError(Exception):
    """A content file is missing, malformed, or refers to something that does not exist."""
            
