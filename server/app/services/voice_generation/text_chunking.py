def split_chatterbox_text(text: str, max_length: int = 100) -> list[str]:
    """Split long Chatterbox input near word boundaries."""
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_length, len(text))
        if end < len(text):
            boundary = max(
                (index for index in range(start, end) if text[index].isspace()),
                default=-1,
            )
            if boundary > start:
                end = boundary + 1
        chunks.append(text[start:end])
        start = end
    return chunks
