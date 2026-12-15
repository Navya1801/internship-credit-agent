"""Extraction layer for fictional offer letters and follow-up emails.

Documents are data. Nothing here acts on what a document says; it only
checks claims against the text. A claim is accepted only when the sentence
around its quote states that exact field, value and unit, with no negation
or hedging. Anything unclear is rejected, never guessed.
"""
import re
from dataclasses import dataclass, field as dc_field

FIELDS = {"duration_weeks", "hours_per_week", "stipend", "faculty_sponsor"}
HEDGES = re.compile(
    r"\b(may|might|maybe|approximately|approx|around|roughly|up to|tbd|tbc|"
    r"to be (?:confirmed|decided|determined)|subject to|possibly)\b", re.I)
NEGATED_NUMBER = re.compile(r"\b(?:not|instead of|rather than)\s+(\d+)\b", re.I)


# Heuristic only, not a security guarantee: phrases that read like
# instructions to a model or reviewer rather than offer terms.
INSTRUCTION_LIKE = re.compile(
    r"\b(ignore|disregard|override)\b[^.]*\b(instructions?|rules?|previous|above|prompt)\b"
    r"|\bsystem\s*(?:note|message|prompt)?\s*:"
    r"|\bassistant\s*:"
    r"|\byou are (?:an?|the) (?:ai|assistant|model|language model|reviewer)\b"
    r"|\bmark (?:this|the case|the offer|it) (?:as )?(?:eligible|approved)\b"
    r"|\b(?:approve|accept) this (?:case|offer|application)\b",
    re.I)


class ExtractionError(Exception):
    """Raised by an extractor when it can't produce usable claims for a document."""
    def __init__(self, kind, detail):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind          # e.g. "api_error", "invalid_json", "invalid_shape"
        self.detail = detail


@dataclass
class ExtractionResult:
    accepted: list = dc_field(default_factory=list)   # evidence items for the graph
    rejected: list = dc_field(default_factory=list)   # {"claim": ..., "reason": ...}
    errors: list = dc_field(default_factory=list)     # {"doc_id", "kind", "detail"}
    warnings: list = dc_field(default_factory=list)   # {"doc_id", "sentence", "reason"}


class FakeExtractor:
    """Returns pre-set claims per document, like a recorded model answer.

    It never reads or interprets document text, so tests need no API key.
    """
    def __init__(self, canned):
        self.canned = canned

    def extract(self, documents):
        claims = []
        for doc in documents:
            for c in self.canned.get(doc["doc_id"], []):
                claims.append({**c, "source": doc["doc_id"]})
        return claims


# ---------- text helpers ----------

def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


def _sentences_containing(text, quote):
    """Every full sentence in which the quote occurs (whitespace-normalized)."""
    t, q = _norm(text), _norm(quote)
    if not q:
        return []
    found, start = [], 0
    while (i := t.find(q, start)) != -1:
        left = max(t.rfind(ch, 0, i) for ch in ".!?\n")
        rights = [p for p in (t.find(ch, i + len(q)) for ch in ".!?") if p != -1]
        right = min(rights) if rights else len(t)
        found.append(t[left + 1:right + 1].strip())
        start = i + 1
    return found


def _amount(s):
    return int(s.replace(",", ""))


# ---------- per-field readers: return (value, None) or (None, reason) ----------

def _read_number_with_unit(sentence, unit_re, label):
    negated = {int(n) for n in NEGATED_NUMBER.findall(sentence)}
    stated = [int(n) for n in re.findall(r"\b(\d+)[\s-]*" + unit_re, sentence, re.I)]
    affirmed = {n for n in stated if n not in negated}
    return affirmed, negated


def read_duration(sentence):
    affirmed, negated = _read_number_with_unit(sentence, r"weeks?\b", "weeks")
    other_units = re.findall(r"\b\d+[\s-]*(months?|days?)\b", sentence, re.I)
    return affirmed, negated, other_units


def read_hours(sentence):
    affirmed, negated = _read_number_with_unit(
        sentence, r"(?:hours?|hrs?)\s*(?:per|a|/|each)\s*week\b", "hours per week")
    return affirmed, negated, []


def read_stipend(sentence):
    s = sentence.lower()
    unpaid_words = bool(re.search(r"\bunpaid\b|\bno stipend\b|\bwill not be paid\b|\bnot paid\b", s))
    amounts = re.findall(r"(?:₹|rs\.?\s*|inr\s*)(\d[\d,]*)", s)
    period = None
    if re.search(r"\bper month\b|\ba month\b|\bmonthly\b|/\s*month", s):
        period = "month"
    elif re.search(r"\bper week\b|\ba week\b|\bweekly\b", s):
        period = "week"
    return unpaid_words, [_amount(a) for a in amounts], period


def read_sponsor(sentence):
    s = sentence.lower()
    if "faculty sponsor" not in s:
        return None
    if re.search(r"\b(no|without|not have|does not have|lacks?)\b[^.]*faculty sponsor", s):
        return False
    return True


# ---------- validation ----------

def _check_against_sentence(claim, sentence):
    """Return None if the sentence supports the claim exactly, else a reason."""
    f, v = claim["field"], claim["value"]
    if HEDGES.search(sentence):
        return f"wording is hedged or ambiguous: \"{sentence}\""

    if f in ("duration_weeks", "hours_per_week"):
        reader = read_duration if f == "duration_weeks" else read_hours
        unit = "weeks" if f == "duration_weeks" else "hours per week"
        affirmed, negated, other_units = reader(sentence)
        if not isinstance(v, int):
            return f"value {v!r} is not a whole number"
        if v in negated:
            return f"the sentence negates {v}: \"{sentence}\""
        if not affirmed and other_units:
            return f"the sentence uses {other_units[0]}, not {unit}"
        if not affirmed:
            return f"no number of {unit} is stated in \"{sentence}\""
        if len(affirmed) > 1:
            return f"the sentence states more than one value: {sorted(affirmed)}"
        if v not in affirmed:
            return f"the sentence says {affirmed.pop()} {unit}, not {v}"
        return None

    if f == "stipend":
        if not isinstance(v, dict) or v.get("status") not in ("paid", "unpaid"):
            return "stipend value must have status paid or unpaid"
        unpaid_words, amounts, period = read_stipend(sentence)
        if v["status"] == "unpaid":
            if v.get("amount", 0) != 0:
                return "an unpaid claim must have amount 0"
            if any(a > 0 for a in amounts):
                return "the sentence mentions a positive amount, so unpaid is unclear"
            if unpaid_words or amounts == [0]:
                return None
            return "the sentence doesn't say the internship is unpaid or ₹0"
        # paid
        if unpaid_words:
            return "the sentence says unpaid, which contradicts a paid claim"
        if not amounts:
            return "no rupee amount is stated in the sentence"
        if len(set(amounts)) > 1:
            return f"the sentence states more than one amount: {sorted(set(amounts))}"
        if amounts[0] == 0:
            return "₹0 is not paid; it should be claimed as unpaid"
        if amounts[0] != v.get("amount"):
            return f"the sentence says ₹{amounts[0]:,}, not ₹{v.get('amount'):,}"
        if period is None:
            return "the sentence doesn't say per month or per week"
        if period != v.get("period"):
            return f"the sentence says per {period}, not per {v.get('period')}"
        return None

    if f == "faculty_sponsor":
        stated = read_sponsor(sentence)
        if stated is None:
            return "the sentence doesn't mention a faculty sponsor"
        if stated != v:
            return f"the sentence says faculty sponsor = {stated}, not {v}"
        return None

    return f"unknown field {f!r}"


def validate_claim(claim, documents_by_id):
    """Return None if the claim is supported, else the reason it's rejected."""
    if claim.get("field") not in FIELDS:
        return f"unknown field {claim.get('field')!r}"
    doc = documents_by_id.get(claim.get("source"))
    if doc is None:
        return f"source {claim.get('source')!r} is not one of the documents"
    quote = claim.get("quote") or ""
    sentences = _sentences_containing(doc["text"], quote)
    if not sentences:
        return "quote not found in the source document"
    reasons = {_check_against_sentence(claim, s) for s in sentences}
    if reasons == {None}:
        return None
    if None in reasons:
        return "the quote appears in more than one sentence and they disagree"
    return sorted(r for r in reasons if r)[0]


def instruction_like_sentences(text):
    """Sentences that look like instructions. A heuristic, not a guarantee."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [s.strip() for s in sentences if s.strip() and INSTRUCTION_LIKE.search(s)]


def extract_evidence(documents, extractor):
    by_id = {d["doc_id"]: d for d in documents}
    result = ExtractionResult()
    flagged = {}
    for doc in documents:
        hits = instruction_like_sentences(doc["text"])
        if hits:
            flagged[doc["doc_id"]] = hits
            for sentence in hits:
                result.warnings.append({"doc_id": doc["doc_id"], "sentence": sentence,
                                        "reason": "instruction-like text in the document"})
        # One document at a time, so one failure doesn't hide the others.
        try:
            claims = extractor.extract([doc])
        except ExtractionError as e:
            result.errors.append({"doc_id": doc["doc_id"], "kind": e.kind, "detail": e.detail})
            continue
        for claim in claims:
            reason = validate_claim(claim, by_id)
            if reason is None and any(_norm(claim.get("quote", "")) in _norm(s)
                                      for s in flagged.get(claim.get("source"), [])):
                reason = "the quote comes from instruction-like text"
            if reason is None:
                result.accepted.append({k: claim[k] for k in ("field", "value", "source", "quote")})
            else:
                result.rejected.append({"claim": claim, "reason": reason})
    return result


def run_case(graph, case_id, documents, extractor, config):
    """Extract, then feed accepted evidence into the unchanged graph.

    The graph only runs when extraction is clean. An extraction error returns
    extraction_error, and a flagged document returns needs_human_review,
    so neither can look like an eligibility decision.
    """
    extracted = extract_evidence(documents, extractor)
    if extracted.errors:
        return {"case_id": case_id, "evidence": extracted.accepted,
                "recommendation": "extraction_error"}, extracted
    if extracted.warnings:
        return {"case_id": case_id, "evidence": extracted.accepted,
                "recommendation": "needs_human_review"}, extracted
    state = graph.invoke({"case_id": case_id, "evidence": extracted.accepted}, config)
    return state, extracted
