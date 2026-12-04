"""Regression checks for blinded scoring, cue integrity and indeterminate dispatch."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from . import experiment as e
from .live import classifier

CAL = dict(passed=True, dark_threshold=5, centroids={
    name:dict(zip(("red","green","blue","clear"),values))
    for name,values in {"DARK":(1,1,1,3),"RED":(20,3,3,26),"BLUE":(3,3,20,26),
                        "GREEN":(3,20,3,26),"WHITE":(18,18,18,54)}.items()})
PARAMS = classifier(CAL)


def samples(signal, length=120):
    return [dict(host_ns=i*50_000_000,seq=i,status="OK",mode="OBSERVE",
                 **CAL["centroids"][signal if 45<=i<45+length else "DARK"]) for i in range(150)]


class Scoring(unittest.TestCase):
    def test_positive_and_sham(self):
        for color in ("RED","GREEN","BLUE","WHITE","DARK"):
            r=e.score(samples(color),2e9,0,PARAMS)
            self.assertTrue(r["valid"])
            self.assertEqual(r["colors"],[] if color=="DARK" else [color.lower()])

    def test_short_flash_and_corrupt_stream(self):
        rows=samples("RED",2)
        self.assertEqual(e.score(rows,2e9,0,PARAMS)["colors"],[])
        del rows[60]
        self.assertFalse(e.score(rows,2e9,0,PARAMS)["valid"])

    def test_interrupted_dispatch(self):
        with TemporaryDirectory() as out, patch.object(e,"RUNS",Path(out)):
            plan=e.make_plan("TEST","first-light")
            spec=e.summarize(plan)
            self.assertEqual(sum(not t["sham"] for t in spec["trials"]),4)
            (plan.parent/spec["trials"][0]["id"]).mkdir()
            result=e.analyze(plan.parent)
            self.assertEqual(len(result),1)
            self.assertFalse(result[0]["valid"])
            plan.write_text("{}",encoding="utf-8")
            with self.assertRaises(ValueError):
                e.summarize(plan)


if __name__=="__main__":
    unittest.main()

