"""Numeric display tokens, preserving signs, complete numbers and unit suffixes.

This checks presence in native tables. Ledger checks and visual review separately
check the association with a row, quantity, unit and price year.
"""
import math,re,unicodedata
_UNITS=r'(?:bn|billion|mn|million|thousand|nm|km|kt|kg|mg|[µμu]g|ml|mm|cm|ppb|ppm|pct|percent|hrs?|hours?|days?|years?|h|s|g|l|m)'
_NUMBER=re.compile(r'(?<![\w.+-])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)(?=(?:'+_UNITS+r')?(?:[^\w.]|\.(?!\d)|$))',re.I)
def numbers(text):
 text=re.sub(r'10([⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)',lambda m:'10^'+m[1].translate(str.maketrans('⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹','+-0123456789')),str(text))
 text=unicodedata.normalize('NFKC',text).replace('−','-')
 # Remove actual thousands separators, never arbitrary commas/decimal points.
 text=re.sub(r'(?<![\w.])([+-]?\d{1,3}(?:[, ]\d{3})+(?:\.\d+)?)(?!\d)',lambda m:m[0].replace(',','').replace(' ',''),text)
 text=re.sub(r'(\d+(?:\.\d+)?)\s*[×x*]\s*10\s*\^?\s*([+-]?\d+)',r'\1e\2',text)
 for match in _NUMBER.finditer(text):
  value=float(match[1])
  if math.isfinite(value):yield value

def contains_number(text,expected,absolute=1e-8,relative=1e-8):
 return any(abs(v-expected)<=max(absolute,abs(expected)*relative) for v in numbers(text))
