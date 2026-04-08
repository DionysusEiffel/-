from pypinyin import lazy_pinyin, Style


def to_pinyin_initials(text: str) -> str:
    if not text:
        return ""
    initials = lazy_pinyin(text, style=Style.FIRST_LETTER)
    return "".join(initials).upper()


def match_pinyin(query: str, pinyin_code: str, name: str) -> bool:
    if not query:
        return True
    q = query.upper()
    if pinyin_code and q in pinyin_code.upper():
        return True
    if q in name.upper():
        return True
    return False
