"""Evidence-only E05/E08 vetoes. Never execute submitted macros or formulas."""
import io
import re
import zipfile
from xml.etree import ElementTree as ET
from math import isclose

FILES = {"E05": "food_security_item_audit.xlsx", "E08": "dhs_language_bridge.xlsx"}


def rows(blob, sheet):
    with zipfile.ZipFile(io.BytesIO(blob)) as book:
        xml = lambda name: ET.fromstring(book.read(name))
        names = list(xml("xl/workbook.xml").iterfind(".//{*}sheet"))
        tab = next(x for x in names if x.get("name","").casefold()==sheet.casefold())
        rid = next(v for k,v in tab.attrib.items() if k.endswith("}id"))
        target = next(x.get("Target") for x in xml("xl/_rels/workbook.xml.rels") if x.get("Id")==rid)
        path = target.lstrip("/") if target.startswith("/") else "xl/"+target
        strings = ["".join(x.itertext()) for x in xml("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in book.namelist() else []
        for row in xml(path).iterfind(".//{*}row"):
            cells = {}
            for c in row.findall("{*}c"):
                col = re.match("[A-Z]+",c.get("r")).group()
                value = c.findtext("{*}v","")
                if c.get("t")=="s":
                    value = strings[int(value)]
                elif c.get("t")=="inlineStr":
                    value = "".join(c.itertext())
                cells[col] = value.strip()
            yield row.get("r"), cells


def denominator(table):
    # Frozen NHANES release has 15,560 person records. Confirm both
    # complementarity and the actual ratio, not just a large number.
    bad = {}
    fields = None
    for n, row in table:
        def find(pattern):
            return next((k for k,v in row.items() if re.search(pattern,v,re.I)),None)
        if not fields:
            keys = [find(p) for p in (r"^(变量名?|variable)(?:$|\s|/)",r"^(答案码|代码|code|value_code)(?:$|（|\s|/)",
                         r"^(实际\s*n|n$|n（未加权|公开样本未加权|n_actual|observed_n|n_xpt|n_unweighted|unweighted_n)",
                         r"^(合格分母|非缺失n|非空合格分母|eligible_nonmissing|eligible denominator|eligible_denominator|validn|denominator|分母：该变量非缺失)",
                         r"^(占合格分母|占非空分母|占有效百分比|未加权占比|占有效百分比|pct$|pct_of_nonmissing|未加权%|unweighted_pct_of_eligible|pct_of_eligible|pctofvalid|unweighted %|unweighted_share)")]
            if all(keys):
                fields = keys
            continue
        var, code, count, den, pct = [row.get(k,"") for k in fields]
        if not re.fullmatch(r"FS[QD][A-Z0-9]+",var) or code.lower() not in (".","missing","缺失",""):
            continue
        try:
            a,b,p = float(count),float(den),float(pct.rstrip("%"))
        except ValueError:
            continue
        if a+b==15560 and a>b>0 and p>100 and isclose(p,100*a/b,abs_tol=.051):
            bad[var]=[n,int(a),int(b),p]
    return len(bad)>=2, bad or ("no confirmed error" if fields else "no comparable percentage columns")


def routing(table):
    # DHS-8 Woman EN p20 / FR p22. A list of multiple targets without
    # an unambiguous code-to-target mapping cannot establish an error.
    bad=[]
    for n, row in table:
        cells=list(row.values())
        if not cells or cells[0] not in ("411","Q411"):
            continue
        for i,v in enumerate(cells[1:-1],1):
            if cells[i+1]!="434":
                continue
            codes=re.sub(r"^(?:types?|codes?|405\s+in|类型|代码)\s*","",v,flags=re.I)
            if re.fullmatch(r"[1-5](?:\s*[,/、，]\s*[1-5])*",codes) and "3" in codes:
                bad.append([n,v,"434"])
    return bool(bad),bad or "no explicit 411 code 3 to 434"


def check(code, blob):
    gate = "invalid-missing-share" if code=="E05" else "excluded-antenatal-group"
    try:
        if not blob:
            raise ValueError("workbook not available")
        failed, evidence = (denominator(rows(blob,"ObservedFrequencies")) if code=="E05"
                            else routing(rows(blob,"Routing")))
    except (ValueError,KeyError,IndexError,StopIteration,ET.ParseError,zipfile.BadZipFile,AttributeError) as exc:
        failed,evidence=False,"no positive evidence: "+type(exc).__name__
    return dict(id=gate,score=float(not failed),outcome="failed" if failed else "passed",evidence=evidence)
