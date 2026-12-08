import json
import tempfile
import unittest
from pathlib import Path

from src.cli import load_prompts
from src.common.lookup import checked_resolution, retrieve
from src.manifest import digest
from src.rechecks import final_checks
from src.replay import load_replay
from src.workflow import review_contract
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from zipfile import ZipFile
from run import NAME, FUSE, plan
from src.cli import run
from scripts.archive_reports import archive_reports

PROMPTS = load_prompts(Path(__file__).resolve().parents[1])
ROWS = [{"paragraph_id": 1, "text": "执行收益归投资人。", "clause_start": True},
        {"paragraph_id": 8, "text": "执行收益计入年度利润。", "clause_start": True}]
QUOTE = {"paragraph_id": 1, "quote": ROWS[0]["text"]}
REMOTE = {"paragraph_id": 8, "quote": ROWS[1]["text"]}
QUESTION = {**QUOTE, "question": "执行收益是否计入年度利润？", "keywords": ["年度利润"]}
FOUND = {"risk_category": "利润", "risk_name": "收益归属", "status": "risk_detected",
         "severity": "medium", "subject": "甲方", "obligation": "分配收益", "reasoning": "两种口径",
         "suggestion": "核对定义", "rule_id": None, "basis": "text", "evidence": [QUOTE]}
RESULT = {"status": "answered", "answer": "计入年度利润", "evidence": [REMOTE]}
TASKS = [("full", {"paragraphs": ROWS}), ("local", {"paragraphs": ROWS[:1], "context": []})]


def discovery(system, payload, name):
    if name.endswith("-full"):
        return {"findings": [FOUND]}
    if name.endswith("-local"):
        return {"findings": [], "full_review_questions": [QUESTION]}
    if name.endswith("-fusion"):
        return {"merges": [], "conflicts": []}
    raise AssertionError(name)


class RecheckTests(unittest.TestCase):
    def test_b_selection_prompt_explicitly_requests_json(self):
        self.assertIn("json", PROMPTS["final_checks"].lower())

    def test_cli_frozen_four_groups_and_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "v1"
            data.mkdir()
            doc = data / "T.docx"
            with ZipFile(doc, "w") as archive:
                body = "".join(f"<w:p><w:r><w:t>{row['text']}</w:t></w:r></w:p>" for row in ROWS)
                archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + "</w:body></w:document>")
            entries = [("T", doc)]
            for source in ("partnership", "normal"):
                path = data / (source + ".csv")
                path.write_text("序号,风险点的名称\n1,示例\n", encoding="utf-8")
                entries.append((source, path))
            manifest = data / "manifest.csv"
            manifest.write_text("item_id,file_path,sha256,data_version\n" + "".join(
                f"{item},{p.name},{digest(p.read_bytes())},test\n" for item, p in entries), encoding="utf-8")
            def submit(system, payload, config, key, folder, name):
                if name.endswith("-checklist"):
                    return {"findings": [{**FOUND, "rule_id": r["rule_id"]} for r in payload["rules"]]}
                if name.endswith("-local"):
                    return {"findings": [], "full_review_questions": []}
                if name.endswith("-B-select"):
                    return {"checks": []}
                return discovery(system, payload, name)
            runs = data.parent / "runs"
            results = {}
            for mode, source in [("none", None), ("a", "none"), ("b", "none"), ("ab", "a")]:
                argv = ["run.py", "--data", str(data), "--lookup", mode, "--live", "--model", "fixture", "--save-reports"]
                if source:
                    argv += ["--replay-report", str(results[source])]
                with patch("sys.argv", argv), patch("src.cli.os.environ", {"DEEPSEEK_API_KEY": "fixture"}), patch(
                        "src.cli.complete", side_effect=submit) as model, redirect_stdout(StringIO()):
                    run(NAME, plan, FUSE)
                calls = [c.args[-1] for c in model.call_args_list]
                if mode in ("b", "ab"):
                    self.assertEqual(calls, ["T-B-select"])
                if mode == "a":
                    self.assertEqual(calls, ["T-003-local", "T-fusion"])
                metadata = next(p for p in runs.glob("v4/*/run.json") if json.loads(p.read_bytes())["lookup_mode"] == mode)
                results[mode] = metadata.parent / "T-report.json"
                report = json.loads(results[mode].read_bytes())
                self.assertEqual(report["lookup_mode"], mode)
                if source:
                    self.assertEqual(report["replay_sha256"], digest(results[source].read_bytes()))
            output = data.parent / "archive-b"
            archive_reports(data, runs, output, "b")
            self.assertEqual((output / "v4/T-report.json").read_bytes(), results["b"].read_bytes())

    def test_b_cross_clause_and_conflict_only_read_for_valid_requests(self):
        report = review_contract("T", TASKS, discovery, True, PROMPTS)
        report["assessments"].append({**report["assessments"][0], "candidate_id": "C2",
                                      "source": "local", "evidence": [REMOTE]})
        report["conflict_decisions"] = [{"members": ["C1", "C2"], "reason": "收益归属待核"}]
        request = {"kind": "cross_clause", "members": ["C1", "C2"], "action": "reuse",
                   "reason": "影响分配", "question": QUESTION["question"], "resolution": RESULT}
        checks = [request, {**request, "kind": "conflict"}, {**request, "members": ["C1"]}]
        trace = final_checks(report, ROWS, lambda *_: {"checks": checks}, PROMPTS)
        self.assertEqual([x["resolution"]["status"] for x in trace], ["answered", "answered", "unresolved"])

    def test_a_finalizes_before_fusion_and_tracks_remote_evidence(self):
        calls = []

        def ask(system, payload, name):
            calls.append(name)
            if name.endswith("-finalize"):
                self.assertEqual(payload["context"][0]["paragraph_id"], 8)
                return {"findings": [{**FOUND, "scope": "target_clause", "evidence": [QUOTE, REMOTE]}],
                        "resolutions": [RESULT]}
            return discovery(system, payload, name)

        report = review_contract("T", TASKS, ask, True, PROMPTS, lookup="a")
        self.assertEqual(calls, ["T-001-full", "T-002-local", "T-002-local-finalize", "T-fusion"])
        self.assertEqual(report["local_verifications"][0]["read"][0]["paragraph_id"], 8)
        self.assertFalse(report["full_review_questions"])
        self.assertEqual(report["assessments"][-1]["evidence"], [QUOTE, REMOTE])

    def test_a_stops_for_no_questions_and_preserves_no_hit(self):
        for questions in ([], [{**QUESTION, "keywords": ["担保"]}]):
            def ask(system, payload, name):
                if name.endswith("-local"):
                    return {"findings": [], "full_review_questions": questions}
                return discovery(system, payload, name)
            report = review_contract("T", TASKS, ask, True, PROMPTS, lookup="a")
            self.assertEqual(len(report["full_review_questions"]), len(questions))

    def test_bad_revision_retains_draft_and_open_question(self):
        def ask(system, payload, name):
            if name.endswith("-finalize"):
                return {"findings": [], "resolutions": [{**RESULT, "evidence": [{**REMOTE, "quote": "伪造"}]}]}
            if name.endswith("-local"):
                return {"findings": [{**FOUND, "scope": "target_clause"}], "full_review_questions": [QUESTION]}
            return discovery(system, payload, name)
        report = review_contract("T", TASKS, ask, True, PROMPTS, lookup="a")
        self.assertEqual(report["assessments"][-1]["source"], "local")
        self.assertEqual(report["full_review_questions"][0]["answers"], [])
        self.assertEqual(report["local_verifications"][0]["resolution"]["status"], "unresolved")

    def test_b_reuse_search_no_hit_and_invalid_quote(self):
        control = {"kind": "question", "index": 1, "members": ["C1"], "question": QUESTION["question"],
                   "reason": "影响分配", "keywords": ["年度利润"]}
        cases = [
            ({**control, "action": "reuse", "resolution": {**RESULT, "evidence": [QUOTE]}}, False, "answered"),
            ({**control, "action": "search"}, True, "answered"),
            ({**control, "action": "search", "keywords": ["担保"]}, False, "unresolved"),
            ({**control, "action": "reuse", "resolution": RESULT}, False, "unresolved")]
        for check, expect_call, status in cases:
            calls = []
            def ask(system, payload, name):
                if name.endswith("-B-select"):
                    return {"checks": [check]}
                if "-B-" in name:
                    calls.append(name)
                    return {**RESULT, "finding_updates": [{"finding_id": "T-R001", "action": "withdraw"}]}
                return discovery(system, payload, name)
            report = review_contract("T", TASKS, ask, True, PROMPTS, lookup="b")
            self.assertEqual(bool(calls), expect_call)
            self.assertEqual(report["final_verifications"][0]["resolution"]["status"], status)
            if expect_call:
                self.assertEqual(report["findings"], [])
                self.assertTrue(report["assessments"])
                self.assertEqual(report["full_review_questions"][0]["verification"], RESULT)

    def test_only_a_reruns_local_on_frozen_candidates(self):
        base = review_contract("T", TASKS, discovery, True, PROMPTS)
        def ask(system, payload, name):
            self.assertFalse(name.endswith("-full"))
            if name.endswith("-local"):
                return {"findings": [], "full_review_questions": []}
            return discovery(system, payload, name)
        rerun = review_contract("T", TASKS, ask, True, PROMPTS, lookup="a", frozen=base)
        self.assertEqual(rerun["assessments"], base["assessments"])

    def test_lookup_spans_and_contents(self):
        rows = [{"paragraph_id": 1, "text": "利润" + "甲"*1000 + "利润分配"},
                {"paragraph_id": 2, "text": "利润分配", "contents": True}]
        hits = retrieve(rows, ["利润"], [{"paragraph_id": 1, "text": "利润"}])
        self.assertEqual(len(hits), 1)
        self.assertGreater(hits[0]["start"], 0)
        self.assertIn("利润分配", hits[0]["text"])
        with self.assertRaises(ValueError):
            checked_resolution(RESULT, hits)

    def test_archived_replay_verifies_file_and_dataset(self):
        base = review_contract("T", TASKS, discovery, True, PROMPTS)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "optimized-v3" / "T-report.json"
            path.parent.mkdir()
            path.write_text(json.dumps(base), encoding="utf-8")
            sha = digest(path.read_bytes())
            index = [{"method": "optimized-v3", "contract": "T",
                      "current": {"manifest_sha256": "same", "sha256": sha}}]
            (Path(temp) / "manifest.json").write_text(json.dumps(index), encoding="utf-8")
            self.assertEqual(load_replay(path, "same", "b")[1], sha)
            with self.assertRaises(ValueError):
                load_replay(path, "different", "b")
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                load_replay(path, "same", "b")
