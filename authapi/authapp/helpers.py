import base64 
import binascii
from datetime import datetime


def safe_b64encode(text: str) -> str:
    return base64.b64encode(text.encode()).decode()

def safe_b64decode(encoded: str) -> str:
    try:
        print(encoded)
        ascii_encoded = encoded.encode("ascii")
        print(ascii_encoded)
        return base64.b64decode(ascii_encoded).decode("utf-8")
    except (binascii.Error, UnicodeEncodeError, UnicodeDecodeError, ValueError):
        return encoded


def format_to_yyyy_mm_dd(date_str):
    if not date_str:
        return None

    date_str = date_str.strip()

    input_formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%b %Y",
        "%B %Y",
        "%Y",
    ]

    for fmt in input_formats:
        try:
            parsed_date = datetime.strptime(date_str, fmt)
            return parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            
            continue
    
    return None
