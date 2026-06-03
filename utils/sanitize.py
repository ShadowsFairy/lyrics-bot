import re
import urllib.parse

MAX_QUERY_LENGTH = 150

def sanitize_input(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r" {2,}", " ", text).strip()
    return text[:MAX_QUERY_LENGTH]

def encode_callback(value: str, max_len: int = 60) -> str:
    return urllib.parse.quote(value, safe="")[:max_len]

def decode_callback(value: str) -> str:
    try:
        return urllib.parse.unquote(value)
    except Exception:
        return value