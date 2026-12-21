"""Task-specific final evidence checks; standard library only, no candidate execution.

Gate checks establish artifact usability and replay (relative gate weights only).
Final aggregation is trusted G times scientific L, never additive artifact points.
Zero-weight arithmetic diagnostics are evidence for the judge, not layout-dependent
scientific pass conditions.
"""
import csv
import math
from pathlib import Path
import re


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    return result if math.isfinite(result) else None


def _normal(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _matrices(book):
    sheets = book.get("value_matrices", book.get("sheets", {})) if isinstance(book, dict) else {}
    if isinstance(sheets, dict):
        for name, matrix in sheets.items():
            if isinstance(matrix, dict):
                matrix = matrix.get("values", matrix.get("rows", matrix.get("data", [])))
            if isinstance(matrix, list):
                yield str(name), matrix
    elif isinstance(sheets, list):
        for item in sheets:
            if isinstance(item, dict):
                yield str(item.get("name", "")), item.get("values", item.get("rows", []))


def _main_records(matrices):
    """Recognize numerical stage tables by column roles, not a sheet identity."""
    aliases = {"subject": {"subject", "outcome"}, "measure": {"measure", "stage", "estimator"},
               "estimate": {"estimate", "coefficient", "point estimate"},
               "classes": {"classes", "n", "observations", "sample size"},
               "schools": {"schools", "clusters", "school clusters"}}
    records = []
    for name, matrix in matrices:
        header = None
        for row in matrix:
            if not isinstance(row, (list, tuple)):
                continue
            labels = [_normal(x) for x in row]
            candidate = {key: next((i for i, x in enumerate(labels) if x in values), None)
                         for key, values in aliases.items()}
            if all(candidate[k] is not None for k in ("subject", "measure", "estimate")):
                header = candidate
                continue
            if header is None:
                continue
            def cell(key):
                i = header.get(key)
                return row[i] if i is not None and i < len(row) else None
            estimate = _number(cell("estimate"))
            if estimate is None:
                continue
            measure = _normal(cell("measure"))
            stage = ("fs" if "first stage" in measure else "rf" if "reduced form" in measure
                     else "iv" if re.search(r"\b(iv|2sls|wald)\b", measure) else None)
            if stage:
                records.append({"subject": str(cell("subject")), "stage": stage, "estimate": estimate,
                                "classes": _number(cell("classes")), "schools": _number(cell("schools")),
                                "sheet": name})
    return records


def _input_facts(trusted_inputs):
    """Reconstruct factual coding/support anchors from trusted CSVs, no oracle."""
    root = trusted_inputs.get("root") if isinstance(trusted_inputs, dict) else None
    if not root:
        return {}
    facts = {}
    for grade in (4, 5):
        file = Path(root) / ("final%d.csv" % grade)
        if not file.is_file():
            continue
        with file.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        def value(row, key):
            return _number(row.get(key))
        scope = [r for r in rows if value(r, "classize") is not None
                 and 1 < value(r, "classize") < 45 and value(r, "c_size") is not None
                 and value(r, "c_size") > 5 and value(r, "c_leom") == 1
                 and value(r, "c_pik") in (1, 2)]
        def valid(r, score, tested):
            y, n = value(r, score), value(r, tested)
            return y is not None and n is not None and n > 0
        facts[grade] = {"input_classes": len(rows), "after_restrictions": len(scope),
                        "raw_unique_class_keys": len({(r.get("schlcode"), r.get("classid")) for r in rows}),
                        "raw_imputation_flags": sum(value(r, "impute") == 1 for r in rows),
                        "restricted_valid_reading": sum(valid(r, "avgverb", "verbsize") for r in scope),
                        "restricted_valid_math": sum(valid(r, "avgmath", "mathsize") for r in scope),
                        "scores_requiring_restoration": sum(value(r, s) is not None and value(r, s) > 100 for r in rows for s in ("avgverb", "avgmath"))}
    # Boundary arithmetic comes from the public design, not reference findings.
    facts["rule_boundary_values"] = {e: e / (((e - 1) // 40) + 1) for e in (40, 41, 80, 81, 120, 121)}
    return facts


def _flow_diagnostics(matrices, facts):
    comparisons = []
    aliases = {"grade": {"grade"}, "input_classes": {"input classes", "raw classes", "input records", "raw records"},
               "after_restrictions": {"after restrictions", "after range restrictions", "eligible classes"}}
    for sheet, matrix in matrices:
        header = None
        for row in matrix:
            if not isinstance(row, (list, tuple)):
                continue
            labels = [_normal(x) for x in row]
            found = {k: next((i for i, text in enumerate(labels) if text in names), None)
                     for k, names in aliases.items()}
            if found["grade"] is not None:
                # Another grade-indexed table ends the flow block.
                header = found if found["input_classes"] is not None else None
                continue
            if header is None:
                continue
            i = header["grade"]
            grade = _number(row[i]) if i < len(row) else None
            if grade not in (4, 5) or grade not in facts:
                continue
            for key in ("input_classes", "after_restrictions"):
                j = header[key]
                if j is not None and j < len(row) and _number(row[j]) is not None:
                    observed = _number(row[j])
                    comparisons.append({"sheet": sheet, "grade": grade, "field": key,
                                        "reported": observed, "trusted_recomputed": facts[grade][key],
                                        "matches": observed == facts[grade][key]})
    return comparisons


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted if isinstance(extracted, dict) else {}
    replay_result = replay_result if isinstance(replay_result, dict) else {}
    files = set(extracted.get("files", []) or [])
    books = extracted.get("workbooks", {}) or {}
    sources = extracted.get("source_text", {}) or {}
    bookname = "Class_Size_Threshold_Results.xlsx"
    sourcename = "Class_Size_Threshold_Analysis.Rmd"
    matrices = list(_matrices(books.get(bookname, {})))
    values = [v for _, matrix in matrices for row in matrix if isinstance(row, (list, tuple)) for v in row]
    numeric = [v for v in values if _number(v) is not None]
    prose = [v for v in values if isinstance(v, str) and v.strip()]
    source = sources.get(sourcename, "")
    if isinstance(source, dict):
        source = source.get("text", "")
    checks = []
    def add(identifier, passed, weight, message, evidence):
        checks.append(dict(id=identifier, passed=bool(passed), weight=weight,
                           message=message, evidence=evidence))
    add("workbook_usable", bookname in files and bool(matrices) and bool(numeric) and bool(prose), 5,
        "The contracted workbook must parse into nonempty numerical evidence and explanatory cells; this does not establish scientific validity.",
        {"sheets": [name for name, _ in matrices], "numeric_cells": len(numeric), "text_cells": len(prose)})
    # No literal method words can establish scientific success. Only source presence
    # and a nonempty executable R chunk are checked here; all model logic is judged.
    chunks = re.findall(r"```\{r[^\n]*\}\s*\n(.*?)```", str(source), flags=re.S)
    add("rmd_executable_source_present", sourcename in files and any(c.strip() for c in chunks), 5,
        "The submitted Rmd must contain executable R source, not merely a prose link to unavailable code.",
        {"r_chunks": len(chunks), "source_characters": len(str(source))})
    outputs = set(replay_result.get("output_files", []) or [])
    replay_ok = (bookname in files and sourcename in files and replay_result.get("attempted") is True
                 and replay_result.get("success") is True and replay_result.get("exit_code") == 0
                 and not replay_result.get("error") and bookname in outputs)
    add("empty_output_rebuild", replay_ok, 10,
        "A separate unprivileged replay must rebuild the workbook from the submitted Rmd and trusted CSVs; no source-only/static success.",
        {k: replay_result.get(k) for k in ("attempted", "success", "exit_code", "output_files", "error")})
    records = _main_records(matrices)
    by_subject = {}
    for record in records:
        by_subject.setdefault(record["subject"], {}).setdefault(record["stage"], []).append(record)
    diagnostics = []
    for subject, stages in by_subject.items():
        if all(len(stages.get(k, [])) == 1 for k in ("fs", "rf", "iv")):
            fs, rf, iv = (stages[k][0] for k in ("fs", "rf", "iv"))
            if abs(fs["estimate"]) > 1e-12:
                # Allow displayed rounding, including 3-decimal reference tables.
                ratio = rf["estimate"] / fs["estimate"]
                tolerance = .003 * (1 + abs(ratio))
                diagnostics.append({"subject": subject, "rf_over_fs": ratio, "iv": iv["estimate"],
                                    "ratio_consistent": abs(ratio-iv["estimate"]) <= tolerance,
                                    "class_counts": [r["classes"] for r in (fs, rf, iv)],
                                    "school_counts": [r["schools"] for r in (fs, rf, iv)]})
    add("diagnostic_iv_arithmetic", bool(diagnostics) and all(d["ratio_consistent"] for d in diagnostics), 0,
        "Where a unique stage triplet is machine-identifiable, IV must equal reduced form / first stage up to display rounding. Other valid layouts are judged semantically, not penalized here.",
        {"triplets": diagnostics, "deferred_if_unrecognized": not bool(diagnostics)})
    count_evidence = []
    for d in diagnostics:
        rows = [d["class_counts"], d["school_counts"]]
        known = [r for r in rows if all(v is not None for v in r)]
        if known:
            count_evidence.append({"subject": d["subject"], "counts": known,
                                   "same_sample": all(len(set(r)) == 1 and r[0] > 0 for r in known),
                                   "schools_not_classes": all(g is None or n is None or g <= n for g, n in zip(d["school_counts"], d["class_counts"]))})
    add("diagnostic_common_subject_sample", bool(count_evidence) and all(x["same_sample"] and x["schools_not_classes"] for x in count_evidence), 0,
        "Compare actual numerical stage counts within each subject; independent school counts must not exceed class counts. Different subject samples are allowed. Interpretation and full sample reconstruction remain judge work.",
        {"comparisons": count_evidence, "deferred_if_unrecognized": not bool(count_evidence)})
    facts = _input_facts(trusted_inputs)
    flow = _flow_diagnostics(matrices, facts)
    add("diagnostic_independent_input_flow", bool(flow) and all(x["matches"] for x in flow), 0,
        "Independently rebuild input counts, unique class keys, scope restrictions, valid-test/imputation facts and rule boundaries from trusted CSVs; compare reported flow cells if identifiable. No local-window or coefficient target is frozen. An unsupported alternate layout needs trusted semantic extraction, not assumed success or a candidate penalty.",
        {"trusted_facts": facts, "reported_flow_comparisons": flow, "deferred_if_unrecognized": not bool(flow)})
    return checks

_base_evaluate = evaluate

def _json_evidence_keys(value):
    """JSON evidence object keys only; reject collisions rather than dropping facts."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            name = str(key)
            if name in result:
                raise ValueError('evidence key collision after JSON string conversion')
            result[name] = _json_evidence_keys(item)
        return result
    if isinstance(value, list):
        return [_json_evidence_keys(item) for item in value]
    return value


def evaluate(extracted, trusted_inputs, replay_result):
    ex=extracted if isinstance(extracted,dict) else {}
    results=_base_evaluate(ex,trusted_inputs,replay_result)
    result=next(r for r in results if r['id']=='diagnostic_independent_input_flow')
    facts=result['evidence']['trusted_facts']; flow=result['evidence']['reported_flow_comparisons']
    result['weight']=1
    result['evidence']['independent_computation']={
        'inputs':['final4.csv','final5.csv'],
        'method':'Independently parse both trusted CSVs, apply public class-size/enrollment/public-school restrictions, count eligible classes and valid subject tests; evaluate enrollment rule e/(floor((e-1)/40)+1). Compare reported grade-specific raw and eligible denominators. Candidate local window/estimator/AR sets are not fixed.',
        'computed':facts,
        'comparisons':[{'location':x['sheet'],'grade':x['grade'],'field':x['field'],'observed':x['reported'],'expected':x['trusted_recomputed'],'units':'class records','support':'full grade input / public eligible class population','tolerance':0,'passed':x['matches']} for x in flow]}
    if not ex.get('files'):result['status']='fail';result['passed']=False
    elif not trusted_inputs.get('root') or not all(x in (trusted_inputs.get('files') or {}) for x in ('final4.csv','final5.csv')) or not all(g in facts for g in (4,5)):
        result['status']='error';result['passed']=False
    elif not flow:result['status']='unsupported';result['passed']=False
    else:result['status']='pass' if result['passed'] else 'fail'
    # Normalize outward evidence only AFTER all numerical/status comparisons above.
    json_facts = _json_evidence_keys(facts)
    result['evidence']['trusted_facts'] = json_facts
    result['evidence']['independent_computation']['computed'] = json_facts
    return results
