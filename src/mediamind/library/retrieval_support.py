"""Conservative detail checks, separate from ranking or confidence estimates.

These checks do not prove entailment. They reject evidence that lacks an explicit
requested measurement or product identifier; English patterns are intentionally
narrow so other-language requests keep semantic retrieval.
"""
import re,unicodedata

def requested_detail_supported(query,text,translation=''):
    # A narrow English regex must not erase valid non-Latin source evidence.
    # Use that passage's own translation if present; otherwise defer to the
    # multilingual grounded reranker, never borrow neighbouring text here.
    if not translation and any(unicodedata.category(c).startswith('L') and ord(c)>0x2ff for c in text):return True
    text=text+(' '+translation if translation else '')
    q=query.lower();t=text.lower()
    # Sensitive/detail-specific requests need that field in the passage, rather
    # than a semantically similar scene from the same source.
    if re.search(r'\b(?:password|passcode)\b',q) and not re.search(r'\b(?:password|passcode)\s*(?:is|:|=)?\s*\S+',t):return False
    if re.search(r'\bssid\b',q) and not re.search(r'\b(?:ssid|network name)\b',t):return False
    if re.search(r'\bdoi\b',q) and not re.search(r'\b10\.\d{4,9}/\S+',t):return False
    if re.search(r'\bisbn\b',q) and not re.search(r'\b(?:isbn[ -]*(?:1[03])?\s*:?)?\s*(?:97[89][ -]?)?\d[\d -]{7,15}[\dX]\b',text,re.I):return False
    if re.search(r'\broom\s+(?:number|no\b)',q) and not re.search(r'\broom\s*(?:number|no\.?|#)?\s*[:=-]?\s*[A-Za-z]?\d+\b',t):return False
    if re.search(r'\b(?:telephone|phone|contact)\s+(?:number|no\b)',q) and not re.search(r'(?:\+?\d[\d ()-]{6,}\d)',t):return False
    if re.search(r'\b(?:confirmation|pnr|booking reference|reservation number)\b',q) and not re.search(r'\b(?:confirmation|confirmed|pnr|reference|reservation)\b.*\b[A-Za-z0-9-]*\d[A-Za-z0-9-]*\b',t):return False
    if re.search(r'\b(?:kilogram|kilograms|kg)\b',q) and not re.search(r'\d+(?:\.\d+)?\s*(?:kg|kilograms?)\b',t):return False
    if re.search(r'\b(?:gram|grams|dosage|dose)\b',q) and not re.search(r'\d+(?:\.\d+)?\s*(?:g|mg|grams?|milligrams?)\b',t):return False
    if re.search(r'\b(?:what time|time of day|start time)\b',q) and not re.search(r'\b\d{1,2}(?::\d{2}|\s*(?:am|pm|a\.m\.|p\.m\.))\b|\b(?:morning|afternoon|evening|noon|midnight|sunrise|sunset)\b',t):return False
    if re.search(r"\b(?:price|cost)\b",q):
        if not re.search(r"[$€£₹]\s*\d|\b\d+(?:\.\d+)?\s*(?:dollars?|rupees?|euros?|pounds?|usd|inr)\b|\b(?:free|complimentary)\b",t):return False
    if re.search(r"\bfull\s+name\b",q):
        if not re.search(r"\b(?:name|named|called|known as)\b",t) and not re.search(r"\b[A-Z][a-z]+\s+[A-Z][a-z]+\b",text):return False
    measure=re.search(r'how\s+many\s+(grams?|kilograms?|millilit(?:er|re)s?|lit(?:er|re)s?)\s+(?:of\s+)?([\w-]+)',q)
    if measure:
        unit,entity=measure.groups()
        units={'gram':r'(?:g|grams?)','kilogram':r'(?:kg|kilograms?)','milliliter':r'(?:ml|milliliters?)','millilitre':r'(?:ml|millilitres?)','liter':r'(?:l|liters?)','litre':r'(?:l|litres?)'}
        pattern=units.get(unit.rstrip('s'),re.escape(unit))
        # Topic and measurement must occur together in the evidence, not in
        # unrelated passages elsewhere in the source (e.g. protein vs paneer).
        if entity not in t or not re.search(r'\b\d+(?:\.\d+)?\s*'+pattern+r'\b',t):return False
    if re.search(r'\b(?:what|which)\s+(?:brand|model)\b|\bbrand\s+and\s+model\b',q):
        identifiers=re.search(r'\b(?:brand|model|manufacturer)\b',t) or re.search(r'\b(?=\w*[A-Za-z])(?=\w*\d)[A-Za-z][A-Za-z0-9-]{2,}\b',text)
        # An explicit named product can also be supported without a model number.
        names=re.findall(r'(?<![.!?])\s([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b',text)
        names=[n for n in names if n not in {'The','This','That','It','He','She','Text','Once','Now','Then','And','Add','No','All','Mix'}]
        topic=re.search(r'\b(?:model|brand)\s+(?:of\s+)?(?:the\s+)?(.+?)(?:\s+(?:is|are|was|were)\b|[?]|$)',q)
        if topic:
            anchors=[w for w in topic.group(1).split() if w not in {'and','model','of','the'}]
            if anchors and not all(w in t for w in anchors):names=[]
        if not identifiers and not names:return False
    return True
