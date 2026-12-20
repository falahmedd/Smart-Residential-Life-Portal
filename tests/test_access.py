import hashlib
import unittest
from unittest.mock import patch
import test_workflows
import access
import db


class AccessTests(unittest.TestCase):
    def setUp(self):
        test_workflows.WorkflowTests.setUp(self)
        access.initialize()

    def test_login_and_role_separation(self):
        self.assertEqual(access.authenticate('student@example.test','StudentDemo9!','student')['id'],self.student)
        self.assertEqual(access.authenticate('staff@example.test','StaffDemo9!','staff')['role'],'staff')
        for role,password in [('staff','StudentDemo9!'),('student','wrong')]:
            with self.assertRaises(ValueError):access.authenticate('student@example.test',password,role)
        row=db.all_rows('SELECT salt,password_hash FROM credentials WHERE user_id=?',(self.student,))[0]
        self.assertNotEqual(row['password_hash'],'StudentDemo9!')
        self.assertEqual(len(row['salt']),32)

    def test_failed_logins_are_persisted_and_locked(self):
        for _ in range(5):
            with self.assertRaises(ValueError):access.authenticate('staff@example.test','wrong','staff')
        with self.assertRaisesRegex(ValueError,'five minutes'):access.authenticate('staff@example.test','StaffDemo9!','staff')
        with patch.object(access.time,'time',return_value=10**12):
            self.assertEqual(access.authenticate('staff@example.test','StaffDemo9!','staff')['id'],self.staff)

    def test_student_registration_cannot_create_staff(self):
        uid=access.register_student('New Demo','new@example.test','Apassword123!')
        self.assertEqual(access.current_user(uid)['role'],'student')
        self.assertEqual(access.authenticate('new@example.test','Apassword123!','student')['id'],uid)
        with self.assertRaises(ValueError):access.register_student('Other','new@example.test','Apassword123!')
        with self.assertRaises(ValueError):access.register_student('Other','x@example.test','short')

    def test_private_question_reply_and_staff_permissions(self):
        reference=access.submit_inquiry('Visitor Demo','','Tours and visits','Can I arrange a residential hall tour?',True)
        inquiry=access.inquiry_by_reference(reference)
        self.assertEqual(inquiry['status'],'New')
        self.assertNotIn('email',inquiry)
        self.assertIsNone(access.inquiry_by_reference('1'))
        self.assertIsNone(access.inquiry_by_reference('VIS-'+'0'*32))
        stored=db.all_rows('SELECT reference_hash FROM visitor_inquiries')[0]
        self.assertEqual(stored['reference_hash'],hashlib.sha256(reference.encode()).hexdigest())
        with self.assertRaises(PermissionError):access.staff_inquiries(self.student)
        with self.assertRaises(PermissionError):access.reply_to_inquiry(self.student,1,'Yes','Answered')
        access.reply_to_inquiry(self.staff,1,'Please contact SRLD to arrange a tour.','Answered')
        self.assertIn('contact SRLD',access.inquiry_by_reference(reference)['reply'])
        access.initialize()
        self.assertEqual(access.inquiry_by_reference(reference)['status'],'Answered')

    def test_question_validation_and_consent(self):
        with self.assertRaises(ValueError):access.submit_inquiry('Visitor','','Other','A valid question here',False)
        with self.assertRaises(ValueError):access.submit_inquiry('Visitor','notemail','Other','A valid question here',True)
        reference=access.submit_inquiry('Visitor','','Other','A valid question here',True)
        with self.assertRaises(ValueError):access.reply_to_inquiry(self.staff,1,'','Answered')
        self.assertEqual(access.inquiry_by_reference(reference)['reply'],'')
