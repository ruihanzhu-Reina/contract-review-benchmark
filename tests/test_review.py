import unittest
from pathlib import Path

from src.cli import load_prompts
from src.common.fusion import consolidate
from src.common.parser import slices
from src.workflow import checklist_tasks, findings, review_contract

PROMPTS = load_prompts(Path(__file__).resolve().parents[1])


def all_tasks(rows, rules):
    yield from checklist_tasks(rows, rules)
    yield "full", {"paragraphs": rows}
    for part in slices(rows):
        yield "local", part


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(paragraph_id=i, text=f"样例条款 {i}", section="", clause_start=i != 2)
                     for i in range(1, 4)]
        self.rules = [{"rule_id": f"r{i}"} for i in range(11)]
        self.item = dict(risk_name="样例风险", risk_category="示例", subject="甲方",
                         obligation="交货", status="risk_detected", severity="low", basis="text",
                         reasoning="示例依据", suggestion="修订示例", rule_id=None,
                         evidence=[{"paragraph_id":1,"quote":"样例条款 1"}])

    def test_batch_and_autonomous_isolation(self):
        tasks = list(all_tasks(self.rows, self.rules))
        self.assertEqual([len(p["rules"]) for s,p in tasks if s=="checklist"], [10,1])
        self.assertTrue(all("rules" not in p for s,p in tasks if s!="checklist"))

    def test_slices_preserve_clauses(self):
        parts = list(slices(self.rows, 1))
        self.assertEqual([[r["paragraph_id"] for r in p["paragraphs"]] for p in parts], [[1,2],[3]])
        self.assertEqual(parts[0]["context"], [self.rows[2]])

    def test_evidence_and_coverage(self):
        with self.assertRaises(ValueError):
            findings("full", {"paragraphs":self.rows}, {"findings":[{**self.item,"evidence":[{"paragraph_id":2,"quote":"伪造证据"}]}]})
        with self.assertRaises(ValueError):
            findings("checklist", {"paragraphs":self.rows,"rules":self.rules}, {"findings":[]})

    def test_short_contract_splits_and_skips_contents(self):
        rows = [dict(paragraph_id=i, section="", clause_start=True, contents=(i == 1),
                     text=f"第{i}条 样例") for i in range(1, 7)]
        parts = list(slices(rows))
        self.assertEqual([[r["paragraph_id"] for r in p["paragraphs"]] for p in parts],
                         [[2,3,4],[5,6]])

    def test_full_workflow(self):
        def fake(system, payload, name):
            if name.endswith("fusion"):
                return {"merges":[["C1","C12"]],"conflicts":[]}
            if "rules" in payload:
                return {"findings":[{**self.item,"rule_id":r["rule_id"]} for r in payload["rules"]]}
            return {"findings":[self.item]}
        report = review_contract("T", all_tasks(self.rows,self.rules), fake, True, PROMPTS)
        self.assertEqual(len(report["assessments"]), 13)
        self.assertEqual(len(report["findings"]),12)
        self.assertEqual(report["findings"][0]["source"],["checklist","full"])

    def test_conflicting_decisions(self):
        members = [{**self.item,"source":"full","candidate_id":"C1"},
                   {**self.item,"status":"not_detected","source":"checklist","candidate_id":"C2"}]
        with self.assertRaises(ValueError):
            consolidate(members, {"merges":[["C1","C2"]],"conflicts":[]}, "T")
        report = consolidate(members, {"merges":[],"conflicts":[["C1","C2"]]}, "T")
        self.assertEqual(report["findings"][0]["conflicts"], [["C1","C2"]])
