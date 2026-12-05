"""JSON Schemas shared by model-output validation and report consumers."""
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

TEXT = {"type": "string", "pattern": r"\S"}
STATUS = {"enum": ["risk_detected", "not_detected", "not_applicable", "needs_external_verification"]}
SOURCE = {"enum": ["checklist", "full", "local"]}


def record(properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


def array(items):
    return {"type": "array", "items": items}


EVIDENCE = record({"paragraph_id": {"type": "integer", "minimum": 1}, "quote": TEXT})
ASSESSMENT = {
    **{k: TEXT for k in ("risk_name", "risk_category", "subject", "obligation", "reasoning", "suggestion")},
    "status": STATUS, "severity": {"enum": ["high", "medium", "low", "unspecified"]},
    "basis": {"enum": ["text", "omission"]}, "rule_id": {"type": ["string", "null"]},
    "evidence": array(EVIDENCE),
}
ANSWER_SCHEMA = record({"findings": array(record(ASSESSMENT))})
CANDIDATE = {**ASSESSMENT, "candidate_id": TEXT, "source": SOURCE}
GROUPS = array(array(TEXT))
REPORT_SCHEMA = record({
    "contract_id": TEXT, "assessments": array(record(CANDIDATE)), "conflicts": GROUPS,
    "findings": array(record({
        **CANDIDATE, "source": array(SOURCE), "contract_id": TEXT, "finding_id": TEXT,
        "rule_ids": array(TEXT), "candidate_ids": array(TEXT), "conflicts": GROUPS,
    })),
})
ANSWER = Draft202012Validator(ANSWER_SCHEMA)

MEMBERS = {"type": "array", "items": TEXT, "minItems": 2, "uniqueItems": True}
RELATION = {"members": MEMBERS, "reason": TEXT}
QUESTION_FIELDS = {"question": TEXT, "paragraph_id": {"type": "integer", "minimum": 1}, "quote": TEXT}
QUESTION = Draft202012Validator(record(QUESTION_FIELDS))
QUESTION_LINK = Draft202012Validator(record({"index": {"type": "integer", "minimum": 1},
                                            "candidate_id": TEXT, "reason": TEXT}))
DECISION = {
    "merges": Draft202012Validator(record({**RELATION, "primary": TEXT})),
    "conflicts": Draft202012Validator(record(RELATION)),
}
VERSIONED_REPORT = Draft202012Validator({
    "allOf": [REPORT_SCHEMA, record({
        "format_version": {"const": 2},
        "fusion_status": {"enum": ["complete", "partial", "incomplete", "not_required"]},
        "fusion_issues": array({"type": "object"}),
        "conflict_decisions": array(record(RELATION)),
        "full_review_questions": array(record({**QUESTION_FIELDS, "answers": array(QUESTION_LINK.schema)})),
        "findings": array(record({"merge_reason": {"type": ["string", "null"]},
                                  "severity_disputed": {"type": "boolean"}})),
    })]
})
REPORT = Draft202012Validator({"oneOf": [
    {**REPORT_SCHEMA, "not": {"required": ["format_version"]}},
    VERSIONED_REPORT.schema,
]})


def validate(validator, value):
    try:
        validator.validate(value)
    except ValidationError as err:
        raise ValueError(f"{err.json_path}: {err.message}") from err
