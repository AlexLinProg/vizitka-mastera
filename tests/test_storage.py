import unittest

from storage import Storage


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.store = Storage(":memory:")

    def test_new_draft_replaces_old(self):
        first = self.store.start_draft(1, "olga")
        second = self.store.start_draft(1, "olga")
        self.assertIsNone(self.store.get(first["id"]))
        self.assertEqual(self.store.draft_for(1)["id"], second["id"])

    def test_submit_and_status(self):
        r = self.store.start_draft(1)
        self.store.update(r["id"], name="Оля", rating=5, text="Всё отлично")
        self.store.submit(r["id"])
        self.assertIsNone(self.store.draft_for(1))
        self.assertEqual(self.store.pending_for(1)["name"], "Оля")
        self.store.set_status(r["id"], "approved")
        self.assertEqual([x["id"] for x in self.store.by_status("approved")], [r["id"]])
        self.assertEqual(self.store.submitted_since(1, "2000-01-01"), 1)

    def test_update_rejects_unknown_field(self):
        r = self.store.start_draft(1)
        with self.assertRaises(ValueError):
            self.store.update(r["id"], status="approved")

    def test_meta(self):
        self.assertEqual(self.store.get_meta("offset", "none"), "none")
        self.store.set_meta("offset", 5)
        self.store.set_meta("offset", 6)
        self.assertEqual(self.store.get_meta("offset"), "6")


if __name__ == "__main__":
    unittest.main()
