import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db


class RoommateExpansionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_patch = patch.object(db, "DB_PATH", Path(self.tmp.name) / "roommates.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        db.initialize()
        db.initialize_extended()
        db.initialize_upgrade()
        users = db.users()
        self.student = next(x["id"] for x in users if x["email"] == "student@example.test")

    def test_legacy_profile_gets_safe_defaults_and_round_trips(self):
        legacy = {
            "residence_group": "Female", "room_type": "Large Sharing Room",
            "sleep": "Early sleeper", "wake": "Early riser",
            "study": "Quiet room", "cleanliness": 4, "social": "Sometimes",
            "guests": "Rarely", "noise": "Quiet", "smoking": "No",
        }
        db.save_profile(self.student, legacy, True)
        saved = db.my_profile(self.student)
        self.assertEqual(saved["hobbies"], [])
        self.assertEqual(saved["nationality"], "")
        self.assertEqual(saved["languages"], [])

    def test_shared_hobbies_raise_compatibility_but_nationality_does_not(self):
        base = {
            "sleep": "Early sleeper", "wake": "Early riser",
            "study": "Quiet room", "cleanliness": 4, "social": "Sometimes",
            "guests": "Rarely", "noise": "Quiet", "smoking": "No",
            "room_type": "Large Sharing Room", "major": "AI",
            "study_goals": "Academic excellence", "weekend": "Mostly relaxing",
            "temperature": "Cool", "shared_space": "Clean as we go",
            "communication": "Direct and open",
            "languages": ["Arabic", "English"], "hobbies": ["Reading", "Gaming"],
            "interests": ["Technology"], "passions": ["Research"],
            "nationality": "Emirati",
        }
        same = dict(base, nationality="Canadian")
        self.assertEqual(db.match_score(base, same), 100)
        different_hobbies = dict(base, hobbies=["Gardening"])
        self.assertLess(db.match_score(base, different_hobbies),
                        db.match_score(base, same))

    def test_skipping_optional_fields_does_not_cap_the_score(self):
        base = {
            "sleep": "Early sleeper", "wake": "Early riser",
            "study": "Quiet room", "cleanliness": 4, "social": "Sometimes",
            "guests": "Rarely", "noise": "Quiet", "smoking": "No",
            "room_type": "Large Sharing Room",
        }
        # both students skipped every optional field but answered the rest the same
        self.assertEqual(db.match_score(base, dict(base)), 100)
        # if only one of them filled a field in, it still counts against the score
        one_sided = dict(base, hobbies=["Reading"])
        self.assertLess(db.match_score(base, one_sided), 100)


if __name__ == "__main__":
    unittest.main()
