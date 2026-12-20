import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.db"
        self.path_patch = patch.object(db,"DB_PATH",self.path)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        db.initialize()
        db.initialize_extended()
        db.initialize_upgrade()
        accounts = db.users()
        self.student = next(x["id"] for x in accounts if x["email"] == "student@example.test")
        self.other = next(x["id"] for x in accounts if x["email"] == "student2@example.test")
        self.staff = next(x["id"] for x in accounts if x["role"] == "staff")

    def test_request_ownership_and_staff_status(self):
        request_id = db.submit_request(self.student,"Maintenance","Lamp","Not working")
        self.assertEqual([x["id"] for x in db.student_requests(self.student)],[request_id])
        self.assertEqual(db.student_requests(self.other),[])
        with self.assertRaises(PermissionError):
            db.update_request(self.student,request_id,"Resolved","Normal")
        db.update_request(self.staff,request_id,"In progress","High")
        self.assertEqual(db.student_requests(self.student)[0]["status"],"In progress")
        self.assertEqual(db.status_history(self.staff,request_id)[0]["old_status"],"Submitted")

    def test_rsvp_capacity_duplicate_and_cancel(self):
        event_id = db.create_event(self.staff,"Small event","2099-11-01 18:00",1)
        db.change_rsvp(self.student,event_id,True)
        with self.assertRaisesRegex(ValueError,"already"):
            db.change_rsvp(self.student,event_id,True)
        with self.assertRaisesRegex(ValueError,"full"):
            db.change_rsvp(self.other,event_id,True)
        db.change_rsvp(self.student,event_id,False)
        db.change_rsvp(self.other,event_id,True)
        self.assertEqual(db.events_for_student(self.other)[-1]["joined"],1)

    def test_validation_and_faq_abstention(self):
        with self.assertRaises(ValueError):
            db.submit_request(self.student,"Maintenance"," ","details")
        with self.assertRaises(ValueError):
            db.create_event(self.staff,"Event","not a date",2)
        self.assertTrue(db.search_faq("maintenance"))
        self.assertEqual(db.search_faq("zygomorphic quasar"),[])


    def test_housing_and_leadership_review(self):
        h = db.housing_apply(self.student,"202300001","sample@aurak.ac.ae","Female","Fall 2026","Large Sharing Room","")
        a = db.leadership_apply(self.student,"Hall Council","202300001","Junior","I can help","Organized events")
        self.assertEqual(db.housing_records(self.other),[])
        self.assertEqual(db.leadership_records(self.other),[])
        db.housing_decision(self.staff,h,"Under review")
        db.leadership_decision(self.staff,a,"Shortlisted")
        self.assertEqual(db.housing_records(self.student)[0]["status"],"Under review")
        self.assertEqual(db.leadership_records(self.student)[0]["status"],"Shortlisted")
        with self.assertRaises(PermissionError):db.housing_decision(self.student,h,"Approved")

    def test_matching_requires_consent_and_staff_decision(self):
        profile=dict(residence_group="Female",room_type="Large Sharing Room",sleep="Early sleeper",
                     wake="Early riser",study="Quiet room",cleanliness=4,social="Sometimes",
                     guests="Rarely",noise="Quiet",smoking="No")
        with self.assertRaises(ValueError):db.save_profile(self.student,profile,False)
        db.save_profile(self.student,profile,True)
        matches=db.suggestions(self.student)
        self.assertTrue(matches)
        candidate=matches[0]
        with self.assertRaises(ValueError):
            db.assign_roommates(self.staff,self.student,self.student,"A-214","Confirmed",db.timestamp())
        assignment=db.assign_roommates(self.staff,self.student,candidate["user_id"],"A-214","Confirmed",db.timestamp())
        self.assertEqual(db.assignments(self.student)[0]["id"],assignment)
        with self.assertRaises(PermissionError):
            db.remove_assignment(self.student,assignment)
        db.remove_assignment(self.staff,assignment)
        self.assertEqual(db.assignments(self.student),[])

    def test_staff_profile_edit_is_logged(self):
        person=next(x for x in db.profiles(self.staff) if x["user_id"]==self.other)
        edited={field:person[field] for field in db.PROFILE_FIELDS}
        edited["cleanliness"]=5
        with self.assertRaises(PermissionError):
            db.staff_update_profile(self.student,self.other,edited)
        db.staff_update_profile(self.staff,self.other,edited)
        self.assertEqual(db.my_profile(self.other)["cleanliness"],5)
        self.assertEqual(db.all_rows("SELECT COUNT(*) AS n FROM profile_edits")[0]["n"],1)

    def test_announcements_and_classification(self):
        db.publish_announcement(self.staff,"Sample notice")
        self.assertEqual(db.announcements()[0]["message"],"Sample notice")
        self.assertEqual(db.classify_maintenance("The sink is leaking"),"Plumbing")
        self.assertEqual(db.classify_maintenance("No network access"),"Internet")
        self.assertEqual(db.classify_maintenance("Something unusual"),"General Maintenance")

    def test_duplicate_applications_are_blocked(self):
        db.housing_apply(self.student,"202300001","sample@aurak.ac.ae","Female","Fall 2026","Large Sharing Room","")
        with self.assertRaisesRegex(ValueError,"already"):
            db.housing_apply(self.student,"202300001","sample@aurak.ac.ae","Female","Fall 2026","Small Single Room","")
        db.housing_apply(self.student,"202300001","sample@aurak.ac.ae","Female","Spring 2027","Large Sharing Room","")
        with self.assertRaises(ValueError):
            db.housing_apply(self.student,"202300001","sample@aurak.ac.ae","Female","Fall 2026","Double","")
        a=db.leadership_apply(self.student,"Hall Council","202300001","Junior","I can help","")
        with self.assertRaisesRegex(ValueError,"already"):
            db.leadership_apply(self.student,"Hall Council","202300001","Junior","Again","")
        db.leadership_decision(self.staff,a,"Rejected")
        db.leadership_apply(self.student,"Hall Council","202300001","Junior","Second try","")

    def test_past_events_cannot_be_created_or_joined(self):
        with self.assertRaisesRegex(ValueError,"future"):
            db.create_event(self.staff,"Old event","2020-01-01 18:00",5)
        with db.connect() as connection:
            event_id=connection.execute(
                "INSERT INTO events(title,event_date,capacity) VALUES('Past','2020-01-01 18:00',5)"
            ).lastrowid
        with self.assertRaisesRegex(ValueError,"already taken place"):
            db.change_rsvp(self.student,event_id,True)

    def test_old_room_names_are_migrated(self):
        with db.connect() as connection:
            connection.execute("UPDATE roommate_profiles SET room_type='Double'")
        db.initialize_upgrade()
        types={x["room_type"] for x in db.profiles(self.staff)}
        self.assertEqual(types,{"Large Sharing Room"})


if __name__ == "__main__":
    unittest.main()
