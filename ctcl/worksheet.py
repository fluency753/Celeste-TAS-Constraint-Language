"""Evaluate named linear requirements on discrete witnesses, not game physics.

Observed values are not requirements. Conditions apply to one row at a time;
an optional integer inverse varies one field, holding the other inputs fixed.
Use explicit dependencies to invalidate old measurements after an edit.
A check may list in "provides" the fields that were only measured because it
held. Omitting that check makes them stale unless "change" supplies them again.
"""
from fractions import Fraction
from math import ceil, floor


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Fraction)):
        raise ValueError("expected a numeric value or fraction")
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid finite number") from exc


def _mapping(item):
    if not isinstance(item, dict) or not all(isinstance(k, str) and k for k in item):
        raise ValueError("expected a mapping with nonempty names")
    return item


def _names(values):
    if (not isinstance(values, (list, tuple)) or not all(isinstance(x, str) and x for x in values)
            or len(set(values)) != len(values)):
        raise ValueError("expected distinct names")
    return tuple(values)


def _affected(changed, dependencies):
    """The caller must explicitly remeasure every derived field it wants to reuse."""
    dirty = set(changed)
    while True:
        more = {key for key, reads in dependencies.items() if dirty.intersection(reads)} - dirty
        if not more:
            return dirty-set(changed)
        dirty.update(more)


def _restrict(window, factor, offset, low, high):
    """Intersect an inclusive integer window with low <= factor*u+offset < high."""
    a, b = window
    if factor == 0:
        if (low is not None and offset < low) or (high is not None and offset >= high):
            return None
    elif factor > 0:
        if low is not None:
            a = max(a, ceil((low-offset)/factor))
        if high is not None:
            b = min(b, ceil((high-offset)/factor)-1)
    else:
        if low is not None:
            b = min(b, floor((low-offset)/factor))
        if high is not None:
            a = max(a, floor((high-offset)/factor)+1)
    return [a, b] if a <= b else None


def _union(windows):
    merged = []
    for a, b in sorted(windows):
        if merged and a <= merged[-1][1]+1:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    return merged


def _rules(items):
    names = set()
    for item in items:
        if set(_mapping(item))-{"provides"} != {"name", "terms", "band", "source", "back"}:
            raise ValueError("each check needs name, terms, band, source and back; provides is optional")
        _names(item.get("provides", ()))
        name = item["name"]
        if not all(isinstance(item[k], str) and item[k] for k in ("name", "source", "back")) or name in names:
            raise ValueError("provide unique names, a source and a place to revisit")
        names.add(name)
        terms = {k: _number(v) for k, v in _mapping(item["terms"]).items()}
        if not terms or not all(terms.values()):
            raise ValueError("expected at least one term and no zero coefficients")
        band = item["band"]
        if not isinstance(band, (list, tuple)) or len(band) != 2:
            raise ValueError("expected [low, high) bounds")
        low, high = (None if v is None else _number(v) for v in band)
        if (low is None and high is None) or (low is not None and high is not None and low >= high):
            raise ValueError("invalid half-open band")
        yield item, terms, low, high


def _row(label, given, rules, dirty, solve, invalid):
    values = {k: _number(v) for k, v in given.items() if k not in dirty and v is not None}
    field = solve["field"] if solve else None
    window = list(solve["range"]) if solve else None
    issues = []
    uncertain = set()
    for rule, terms, low, high in rules:
        missing = sorted(terms.keys()-values.keys())
        if missing:
            issues.append(dict(name=rule["name"], status="unknown", missing=missing))
        else:
            value = sum(coeff*values[k] for k, coeff in terms.items())
            if (low is not None and value < low) or (high is not None and value >= high):
                issues.append(dict(name=rule["name"], status="outside", value=str(value)))
        if window is not None:
            fixed = terms.keys()-{field}
            unavailable = fixed-values.keys() | (fixed & invalid)
            if unavailable:
                uncertain.update(unavailable)
            else:
                constant = sum((terms[k]*values[k] for k in fixed), Fraction())
                window = _restrict(window, terms.get(field, 0), constant, low, high)
    # A known failed check is enough to disprove a conjunction, but an earlier
    # unknown means we cannot identify the first failing event.
    status = "outside" if any(i["status"]=="outside" for i in issues) else "unknown" if issues else "match"
    answer = dict(id=label, status=status, issues=issues)
    if solve:
        state = "empty" if window is None else "unknown" if uncertain else "found"
        answer["inverse"] = dict(status=state, window=window if state=="found" else None,
                                 recheck=sorted(uncertain))
    return answer


def query(sheet):
    """Pure, JSON-compatible query. A row is one coherent branch, never a mix."""
    if set(_mapping(sheet))-{"values", "rows", "checks", "depends", "change", "omit", "solve"}:
        raise ValueError("unknown worksheet key")
    base = _mapping(sheet.get("values", {}))
    rows = _mapping(sheet.get("rows", {"base": {}}))
    changes = _mapping(sheet.get("change", {}))
    dependencies = {k: _names(v) for k, v in _mapping(sheet.get("depends", {})).items()}
    omitted = _names(sheet.get("omit", []))
    all_rules = tuple(_rules(sheet["checks"]))
    if not set(omitted) <= {r["name"] for r, *_ in all_rules}:
        raise ValueError("unknown omitted check")
    rules = tuple(r for r in all_rules if r[0]["name"] not in omitted)
    if not rules or not rows:
        raise ValueError("need at least one active check and one row")
    fields = {k for _, terms, _, _ in all_rules for k in terms}
    fields.update(k for reads in dependencies.values() for k in reads)
    if changes.keys()-fields:
        raise ValueError("changed field is not used by this sheet")
    if {k for r, *_ in all_rules for k in r.get("provides", ())}-fields:
        raise ValueError("provided field is not used by this sheet")
    # Withdrawing a requirement also withdraws what was measured on its strength.
    lost = {k for r, *_ in all_rules if r["name"] in omitted for k in r.get("provides", ())}
    unlinked = [r["name"] for r, *_ in all_rules if r["name"] in omitted and "provides" not in r]
    dirty = (_affected(lost | changes.keys(), dependencies) | lost)-changes.keys()
    solve = sheet.get("solve")
    invalid = set()
    if solve is not None:
        if set(_mapping(solve)) != {"field", "range"} or solve["field"] not in fields:
            raise ValueError("solve needs a known field and integer range")
        span = solve["range"]
        if (not isinstance(span, (list, tuple)) or len(span)!=2
                or any(type(v) is not int for v in span) or span[0]>span[1]):
            raise ValueError("expected an inclusive integer range")
        invalid = _affected([solve["field"]], dependencies)
    results = []
    for label, row in rows.items():
        if base.keys() & _mapping(row).keys():
            raise ValueError("row fields must not shadow shared values")
        results.append(_row(label, {**base, **row, **changes}, rules, dirty, solve, invalid))
    counts = {key:sum(r["status"]==key for r in results) for key in ("match","outside","unknown")}
    out = dict(counts=counts, rows=results, stale=sorted(dirty), omitted=list(omitted), unlinked=unlinked,
               checks={r["name"]:dict(source=r["source"], back=r["back"], band=r["band"]) for r, *_ in rules})
    if solve:
        union = _union(r["inverse"]["window"] for r in results if r["inverse"]["status"]=="found")
        pending = [r["id"] for r in results if r["inverse"]["status"]=="unknown"]
        out["inverse"] = dict(field=solve["field"], windows=union, unknown_rows=pending,
                              status="partial" if pending else "found" if union else "empty")
    return out
