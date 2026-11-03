"""Character bounded chunks preserve source identity and exact original substrings."""

from app.schemas import SourceBlock


def chunk_blocks(
    blocks: list[SourceBlock], max_chars: int = 1800, overlap: int = 160
) -> list[SourceBlock]:
    if max_chars < 200 or overlap < 0 or overlap >= max_chars:
        raise ValueError("Invalid chunk dimensions")
    result: list[SourceBlock] = []
    for block in blocks:
        if block.structured_data is not None and "heading_context" not in block.structured_data:
            result.append(block)
            continue
        start = 0
        while start < len(block.text):
            end = min(start + max_chars, len(block.text))
            if end < len(block.text):
                boundary = block.text.rfind("\n", start + max_chars // 2, end)
                if boundary >= 0:
                    end = boundary + 1
            result.append(block.model_copy(update={"text": block.text[start:end]}))
            if end == len(block.text):
                break
            start = end - overlap
    return result
