import io
import sqlite3
import unittest
from desk import SCHEMA, ingest, pending, review, review_report


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        with open("demo.csv") as source:
            ingest(self.db, source)
        self.db.commit()

    def test_queue_and_reimport_preserve_review(self):
        self.assertEqual([row[0] for row in pending(self.db, .7)], ["T01", "T02"])
        review(self.db, "T01", "Billing")
        with open("demo.csv") as source:
            self.assertEqual(ingest(self.db, source), 0)
        self.assertEqual([row[0] for row in pending(self.db, .7)], ["T02"])
        with self.assertRaises(ValueError):
            review(self.db, "T01", "Shipping")

    def test_conflict_rolls_back_new_rows(self):
        data = "id,message,prediction,confidence\nX,New,Other,0.5\nT01,Changed,Other,1\n"
        with self.assertRaises(ValueError), self.db:
            ingest(self.db, io.StringIO(data))
        self.assertEqual(self.db.execute("SELECT count(*) FROM tickets").fetchone()[0], 4)

    def test_report_counts_only_reviewed_and_groups_corrections(self):
        self.assertEqual(list(review_report(self.db)), ["Reviewed: 0 | Corrected: 0 | Confirmed: 0"])
        review(self.db, "T01", "Billing")
        review(self.db, "T03", "Billing")
        review(self.db, "T02", "Accounts")
        self.assertEqual(list(review_report(self.db)), [
            "Reviewed: 3 | Corrected: 2 | Confirmed: 1",
            "Shipping -> Billing: 2 (T01, T03)",
        ])
