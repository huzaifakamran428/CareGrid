import re
import unicodedata

def ngo_card_prefix(name):
    words=re.findall(r"[A-Z]+",unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode("ascii").upper())
    words=[word for word in words if word not in {"FOUNDATION","WELFARE","TRUST","SOCIETY","ORGANIZATION","NGO","PAKISTAN","CHARITY"}]
    if not words: return "NG"
    if words[0].startswith("ALKHIDMAT"): return "AK"
    if len(words)>1: return words[0][0]+words[1][0]
    return (words[0]+"G")[:2]
