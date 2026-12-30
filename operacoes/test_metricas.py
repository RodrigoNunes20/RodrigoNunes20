import unittest
import sqlite3
from indicadores import report, HOUR


class Metrics(unittest.TestCase):
    def compute(self, *times):
        return report({"assets": {"A": "TI"}, "tickets": [
            dict(id=i, asset="A", priority="P1", opened=0, closed=t)
            for i, t in enumerate(times)]})

    def test_boundary_and_backlog(self):
        self.assertEqual(self.compute(2*HOUR, 3*HOUR, None),
                         [("P1", 3, 2, 1, 50.0, 150.0)])

    def test_no_closures(self):
        self.assertEqual(self.compute(None)[0][-2:], (None, None))

    def test_chronology(self):
        with self.assertRaises(ValueError):
            self.compute(-1)

    def test_duplicate(self):
        row = dict(id=1, asset="A", priority="P2", opened=0)
        with self.assertRaises(sqlite3.IntegrityError):
            report(dict(assets={"A": "TI"}, tickets=[row, row]))
