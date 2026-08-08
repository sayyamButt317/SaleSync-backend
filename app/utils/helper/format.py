

def normalize_phone(phone: str) -> str | None:

    phone = phone.strip()
    if phone.startswith("+"):
        return None
    digits_only = "".join(filter(str.isdigit, phone))
    if not (7 <= len(digits_only) <= 15):
        return None

    return digits_only

