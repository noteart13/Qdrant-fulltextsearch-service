import re
from typing import List, Optional

def highlight_text(text: str, query: str, tag: str = "em") -> str:
    """
    Highlights occurrences of query words in the text using HTML tags.
    
    Args:
        text (str): The original text.
        query (str): The search query containing words to highlight.
        tag (str): The HTML tag to wrap matches in (default: 'em').
        
    Returns:
        str: Text with highlighted matches.
    """
    if not text or not query:
        return text
        
    # tokenize query loosely
    words = query.split()
    
    # Escape words for regex and create pattern
    # \b matches word boundary to avoid partial matches inside other words
    patterns = [re.escape(word) for word in words]
    combined_pattern = "|".join(patterns)
    
    if not combined_pattern:
        return text
        
    # Case insensitive replacement
    # Using a function for sub to preserve original casing of the match
    def replacer(match):
        return f"<{tag}>{match.group(0)}</{tag}>"
        
    try:
        highlighted = re.sub(
            f"\\b({combined_pattern})\\b", 
            replacer, 
            text, 
            flags=re.IGNORECASE
        )
        return highlighted
    except Exception:
        # Fallback to original text on regex error
        return text
