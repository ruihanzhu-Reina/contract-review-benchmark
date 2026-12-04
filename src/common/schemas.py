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
REPORT = Draft202012Validator(REPORT_SCHEMA)


def validate(validator, value):
    try:
        validator.validate(value)
    except ValidationError as err:
        raise ValueError(f"{err.json_path}: {err.message}") from err
