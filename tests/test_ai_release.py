import json
from unittest.mock import patch
import unittest
import test_workflows
import db
import ai_service
import site_guide

class ReleaseAndAITests(unittest.TestCase):
    setUp = test_workflows.WorkflowTests.setUp
    def test_private_scheduled_public_and_revoked_matches(self):
        profile={k:db.my_profile(self.other)[k] for k in db.PROFILE_FIELDS}
        db.save_profile(self.student,profile,True,True,True)
        db.save_profile(self.other,profile,True,True,True)
        db.assign_roommates(self.staff,self.student,self.other,'A-2','Proposed')
        self.assertEqual(db.assignments(self.student),[])
        self.assertEqual(db.community_matches(self.student),[])
        db.assign_roommates(self.staff,self.student,self.other,'A-2','Confirmed','2099-01-01T12:00:00')
        self.assertEqual(db.assignments(self.student),[])
        db.assign_roommates(self.staff,self.student,self.other,'A-2','Confirmed',db.timestamp())
        self.assertEqual(len(db.assignments(self.student)),1)
        board=db.community_matches(self.student)
        self.assertEqual(len(board),1)
        self.assertNotIn('room',board[0])
        db.save_profile(self.other,profile,True,False,True)
        self.assertEqual(db.community_matches(self.student),[])
        self.assertEqual(db.assignments(self.student),[])
        with self.assertRaises(ValueError):db.assign_roommates(self.staff,self.student,self.other,'A-2','Proposed',db.timestamp())

    def test_ai_faq_rejects_fake_sources_and_abstains(self):
        records=db.faqs()
        with patch.object(ai_service,'generate',return_value={'answer':'Invented','source_ids':[99999]}):
            with self.assertRaises(ai_service.AIError):ai_service.answer_faq('deposit',records)
        with patch.object(ai_service,'generate',return_value={'answer':'Invented','source_ids':[]}):
            self.assertIn('could not find',ai_service.answer_faq('unrelated',records)['answer'])
        with patch.object(ai_service,'generate',return_value={'answer':'Approved answer','source_ids':[records[0]['id']]}):
            self.assertEqual(ai_service.answer_faq('housing',records)['sources'][0]['id'],records[0]['id'])

    def test_ai_matching_consent_anonymization_and_validation(self):
        profile={k:db.my_profile(self.other)[k] for k in db.PROFILE_FIELDS}
        db.save_profile(self.student,profile,True,False,True)
        db.save_profile(self.other,profile,True,False,True)
        first=next(p for p in db.profiles(self.staff) if p['user_id']==self.student)
        with patch.object(ai_service,'generate',return_value={'candidate_id':'C1','reason':'Shared schedule','considerations':'Review habits'}) as mock:
            self.assertEqual(ai_service.recommend_roommate(first,db.profiles(self.staff))['second_id'],self.other)
            sent=json.dumps(mock.call_args.args[1])
            for field in ('student_name','email','user_id'):self.assertNotIn(field,sent)
        with patch.object(ai_service,'generate',return_value={'candidate_id':'invented','reason':'x','considerations':'x'}):
            with self.assertRaises(ai_service.AIError):ai_service.recommend_roommate(first,db.profiles(self.staff))
        first['ai_consent']=0
        with self.assertRaises(ai_service.AIError):ai_service.recommend_roommate(first,db.profiles(self.staff))

    def test_faq_import_is_complete_and_idempotent(self):
        self.assertEqual(len(db.faqs()),50)
        db.initialize_upgrade()
        self.assertEqual(len(db.faqs()),50)
        deposit=next(x for x in db.faqs() if x['question']=='Is a security deposit required?')
        self.assertIn('2000 AED',deposit['answer'])
        self.assertEqual(deposit['source_page'],1)
        with self.assertRaises(PermissionError):db.edit_faq(self.student,deposit['id'],'Housing','q','a')

    def test_chatbot_can_answer_from_the_portal_guide(self):
        records=db.faqs()
        guide=site_guide.GUIDE
        rsvp=next(x for x in guide if 'reserve a seat' in x['question'])
        with patch.object(ai_service,'generate',return_value={'answer':'Use the Events page.','source_ids':[rsvp['id']]}) as mock:
            result=ai_service.answer_faq('where do I reserve a seat?',records,guide)
            sent=mock.call_args.args[1]
            self.assertEqual(len(sent['portal_guide']),len(guide))
            self.assertEqual(len(sent['approved_faqs']),len(records))
        self.assertEqual(result['sources'][0]['id'],rsvp['id'])
        self.assertTrue(result['sources'][0]['guide'])
        # a guide id is still rejected when the guide was not sent
        with patch.object(ai_service,'generate',return_value={'answer':'x','source_ids':[rsvp['id']]}):
            with self.assertRaises(ai_service.AIError):ai_service.answer_faq('events',records)
        # and made up ids are rejected even when the guide was sent
        with patch.object(ai_service,'generate',return_value={'answer':'x','source_ids':[-999]}):
            with self.assertRaises(ai_service.AIError):ai_service.answer_faq('events',records,guide)

    def test_portal_guide_search_and_contact_details(self):
        self.assertEqual(site_guide.search('where do i reserve a seat in an event')[0]['id'],-2)
        contact=site_guide.search('how can i contact the residential life department')[0]
        self.assertIn('srld@aurak.ac.ae',contact['answer'])
        self.assertIn('+971 7 246 8995',contact['answer'])
        self.assertEqual(site_guide.search('who is the president of france'),[])
        faq_ids={x['id'] for x in db.faqs()}
        self.assertFalse(faq_ids & {x['id'] for x in site_guide.GUIDE})
