import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from src.common.llm_client import complete
from src.common.metrics import evidence_positions, macro_average, score_contract
from src.common.schemas import REPORT, validate
from run import NAME, plan


class ModuleTests(unittest.TestCase):
    def test_selected_method(self):
        rows = [dict(paragraph_id=1,text="示例",section="",clause_start=True)]
        sources = [k for k, _ in plan(rows,[{"rule_id":"r1"}])]
        expected = {"baseline-v1":["checklist"], "baseline-v2":["checklist","full"],
                    "optimized-v3":["checklist","full","local"]}
        self.assertEqual(sources, expected[NAME])

    def test_empty_report_schema(self):
        validate(REPORT, {"contract_id":"T","assessments":[],"findings":[],"conflicts":[]})
        with self.assertRaises(ValueError):
            validate(REPORT, {"contract_id":"T","findings":[],"conflicts":[]})

    def test_client_and_logger(self):
        body = {"choices":[{"finish_reason":"stop","message":{"content":"{\"findings\":[]}"}}],
                "usage":{"total_tokens":12},"model":"fixture"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with patch("src.common.llm_client.urlopen", side_effect=[URLError("test"),io.BytesIO(json.dumps(body).encode())]), patch("src.common.llm_client.time.sleep"):
                answer = complete("json", {}, {"model":"fixture"}, "synthetic-token", path,"test")
            self.assertEqual(answer, {"findings":[]})
            calls = [json.loads(x) for x in (path/"calls.jsonl").read_text().splitlines()]
            self.assertIn("error", calls[0])
            self.assertEqual(calls[1]["usage"]["total_tokens"],12)
            self.assertTrue(all("synthetic-token" not in p.read_text() for p in path.iterdir()))

    def test_scores_and_matching(self):
        def risk(rid, quote):
            return {"finding_id":rid, "status":"risk_detected", "conflicts":[],
                    "evidence":[{"paragraph_id":1,"quote":quote}]}
        report={"contract_id":"T","findings":[risk("P1","abc"),risk("P2","ab")]}
        gold={"contract_id":"T","risks":[{"gold_id":"G1","evidence":[{"paragraph_id":1,"quote":"abc"}]}]}
        aligned={"contract_id":"T","pairs":[["P1","G1"],["P2","G1"]]}
        scores=score_contract(report,gold,aligned,{1:"abc"})
        self.assertEqual((scores["tp"],scores["fp"],scores["fn"]),(1,1,0))
        self.assertEqual(scores["duplicate_gold_rate"],1)
        self.assertAlmostEqual(scores["span_f1"],6/8)
        self.assertIsNone(macro_average([scores])["multi_paragraph_recall"])

    def test_ambiguous_evidence(self):
        with self.assertRaises(ValueError):
            evidence_positions([{"paragraph_id":1,"quote":"ab"}],{1:"abab"})
        self.assertEqual(evidence_positions([{"paragraph_id":1,"quote":"ab","start":2}],{1:"abab"}),{(1,2),(1,3)})
