import unittest
from pathlib import Path

from src.cli import load_prompts
from src.common.fusion import comparison_pairs, consolidate
from src.judge_run import capture_contract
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
        parts = list(slices(self.rows, 12))
        self.assertEqual([[r["paragraph_id"] for r in p["paragraphs"]] for p in parts], [[1,2],[3]])
        self.assertEqual(parts[0]["context"], [])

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
                         [[2,3,4,5,6]])

    def test_full_workflow(self):
        def fake(system, payload, name):
            if name.endswith("fusion"):
                return {"merges":[{"members":["C1","C12"],"primary":"C12","reason":"同一交付义务"}],"conflicts":[]}
            if "rules" in payload:
                return {"findings":[{**self.item,"rule_id":r["rule_id"]} for r in payload["rules"]]}
            return {"findings":[{**self.item,"scope":"target_clause"}] if name.endswith("local") else [self.item]}
        report = review_contract("T", all_tasks(self.rows,self.rules), fake, True, PROMPTS)
        self.assertEqual(len(report["assessments"]), 13)
        self.assertEqual(len(report["findings"]),12)
        self.assertEqual(report["findings"][0]["source"],["checklist","full"])
        self.assertEqual(report["findings"][0]["candidate_id"], "C12")

    def test_conflicting_decisions(self):
        members = [{**self.item,"source":"full","candidate_id":"C1"},
                   {**self.item,"status":"not_detected","source":"checklist","candidate_id":"C2"}]
        pairs = comparison_pairs(members, {})
        group = {"members":["C1","C2"],"primary":"C1","reason":"理由"}
        report = consolidate(members, {"merges":[group],"conflicts":[]}, "T", pairs)
        self.assertEqual(report["fusion_status"], "partial")
        report = consolidate(members, {"merges":[],"conflicts":[group]}, "T", pairs)
        self.assertEqual(report["findings"][0]["conflicts"], [["C1","C2"]])

    def test_overlapping_groups_do_not_block_independent_merge(self):
        members = [{**self.item, "source":"full", "candidate_id":f"C{i}"} for i in range(1,6)]
        members[-1]["severity"] = "high"
        groups = [{"members": pair, "primary":pair[-1], "reason":"共同义务"}
                  for pair in (["C1","C2"], ["C2","C3"], ["C4","C5"])]
        for order in (groups, groups[::-1]):
            report = consolidate(members, {"merges":order,"conflicts":[]}, "T", comparison_pairs(members, {}))
            self.assertEqual(len(report["fusion_issues"]), 2)
            self.assertEqual(len(report["findings"]), 4)
            self.assertTrue(report["findings"][-1]["severity_disputed"])
            self.assertEqual(report["findings"][-1]["severity"], "unspecified")

    def test_only_verified_findings_enter_fusion_and_questions_stay_separate(self):
        good = {**self.item, "scope":"target_clause"}
        bad = {**good, "basis":"omission","scope":"whole_contract","evidence":[]}
        question = {"question":"其他条款有约定吗？","paragraph_id":1,"quote":"样例条款 1"}
        answer = {"findings":[bad, good], "full_review_questions":[question]}
        report = capture_contract("T", [("local", {"paragraphs":self.rows})],
                                  lambda *_: answer, True, PROMPTS)
        self.assertEqual(report["full_review_questions"], [{**question, "answers":[]}])
        self.assertEqual(len(report["assessments"]), 1)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["unformatted_answers"][0]["answer"], answer)

    def test_referenced_clause_and_duplicate_article_numbers(self):
        rows = [dict(paragraph_id=i, section="", clause_start=True, text=text)
                for i,text in enumerate(["第一条 适用第三条","第二条 其他规定","第三条 交货",
                                         "附件一：附约","第三条 退款"],1)]
        parts = list(slices(rows, 10))
        self.assertEqual([r["paragraph_id"] for r in parts[0]["context"]], [3])
        rows.insert(3, {**rows[2], "paragraph_id":6})
        self.assertIn("第三条", list(slices(rows, 10))[0]["unresolved_references"])

    def test_long_target_restores_original_text(self):
        row = {**self.rows[0], "text":"第一条 交付。交付后验收。验收后付款。"}
        parts = [r for p in slices([row], 7) for r in p["paragraphs"]]
        self.assertEqual("".join(p["text"] for p in parts), row["text"])
        self.assertTrue(all(p["paragraph_id"] == 1 for p in parts))

    def test_questions_link_only_to_full_scope_evidence(self):
        question = {"question":"其他条款有约定吗？","paragraph_id":1,"quote":"样例条款 1"}
        valid = {"index":1, "candidate_id":"C1", "reason":"全文意见引用了该条款"}
        invalid = {**valid, "candidate_id":"C2"}
        def ask(system, payload, name):
            if name.endswith("fusion"):
                self.assertEqual(payload["full_evidence_candidates"], ["C1"])
                return {"merges":[], "conflicts":[], "question_links":[invalid, valid]}
            if name.endswith("local"):
                return {"findings":[{**self.item,"scope":"target_clause"}], "full_review_questions":[question]}
            return {"findings":[self.item]}
        tasks = [("full", {"paragraphs":self.rows}), ("local", {"paragraphs":self.rows})]
        report = review_contract("T", tasks, ask, True, PROMPTS)
        self.assertEqual(report["full_review_questions"][0]["answers"], [valid])
        self.assertEqual(report["fusion_status"], "partial")
