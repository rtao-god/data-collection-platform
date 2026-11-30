import re
import unicodedata


def normalized_address_key(address: str) -> str:
    normalized = unicodedata.normalize("NFKC", address).casefold()
    return re.sub(r"\s+", " ", normalized).strip()
