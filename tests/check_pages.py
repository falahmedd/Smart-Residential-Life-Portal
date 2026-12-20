from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path.cwd()))
import db,access
from streamlit.testing.v1 import AppTest
with tempfile.TemporaryDirectory() as tmp:
 db.DB_PATH=Path(tmp)/'check.db'
 app=AppTest.from_file(str(Path.cwd()/'app.py'),default_timeout=30).run()
 assert not app.exception,list(app.exception)
 print('Login page OK')
 application=db.housing_apply(1,'DEMO-1','student@example.test','Female','Fall 2026','Large Single Room','')
 db.housing_decision(3,application,'Approved')
 charge=db.create_housing_charge(3,1,'Fall','Large Single Room',application)
 db.make_payment(1,charge,'Student Account')
 next(b for b in app.button if b.label=='Visitor').click().run()
 assert not app.exception,list(app.exception)
 print('Visitor photo tour and tabs OK')
 next(x for x in app.text_input if x.label=='Your name').set_value('Visitor Demo')
 next(x for x in app.text_area if x.label=='Your question').set_value('Can I arrange a residential hall tour?')
 app.checkbox[0].check()
 next(b for b in app.button if b.label=='Send question to staff').click().run()
 assert not app.exception,list(app.exception)
 ref=app.session_state['last_visitor_reference']
 assert access.inquiry_by_reference(ref)['status']=='New'
 print('Visitor submission OK')
 next(b for b in app.button if b.label=='Check reply').click().run()
 assert not app.exception,list(app.exception)
 next(b for b in app.button if b.label=='Back to sign in').click().run()
 next(b for b in app.button if b.label=='Staff').click().run()
 next(x for x in app.text_input if x.label=='Account email').set_value('staff@example.test')
 next(x for x in app.text_input if x.label=='Password').set_value('StaffDemo9!')
 next(b for b in app.button if b.label=='Sign in').click().run()
 assert not app.exception,list(app.exception)
 assert app.session_state['auth_user_id']==3
 print('Staff login OK')
 pages=['Dashboard','Service requests','Housing applications','Housing fees & payments','RA and Hall Council','Roommate management','Community matches','Events management','Announcements','Analytics','Visitor questions','FAQ management','AI settings']
 for page in pages:
  next(b for b in app.sidebar.button if page in b.label).click().run()
  assert not app.exception,(page,list(app.exception))
  print('Staff',page,'OK')
 next(b for b in app.sidebar.button if 'Visitor questions' in b.label).click().run()
 next(x for x in app.text_area if x.label=='Staff reply').set_value('Please contact SRLD to arrange your tour.')
 next(x for x in app.selectbox if x.label=='Update status').select('Answered')
 next(b for b in app.button if b.label=='Save staff reply').click().run()
 assert not app.exception,list(app.exception)
 assert access.inquiry_by_reference(ref)['status']=='Answered'
 print('Staff reply saved OK')
 next(b for b in app.sidebar.button if b.label=='Sign out').click().run()
 assert 'auth_user_id' not in app.session_state
 next(x for x in app.text_input if x.label=='Account email').set_value('student@example.test')
 next(x for x in app.text_input if x.label=='Password').set_value('StudentDemo9!')
 next(b for b in app.button if b.label=='Sign in').click().run()
 assert not app.exception,list(app.exception)
 for page in ['Home','Housing registration','Housing fees & payments','Maintenance request','My requests','RA and Hall Council','Roommate matcher','Community matches','Events','FAQ help']:
  next(b for b in app.sidebar.button if page in b.label).click().run()
  assert not app.exception,(page,list(app.exception))
  print('Student',page,'OK')
 next(b for b in app.sidebar.button if b.label=='Sign out').click().run()
 next(b for b in app.button if b.label=='Visitor').click().run()
 next(x for x in app.text_input if x.label=='Private reference code').set_value(ref)
 next(b for b in app.button if b.label=='Check reply').click().run()
 assert not app.exception,list(app.exception)
 assert any('Please contact SRLD to arrange your tour.' in x.value for x in app.markdown)
 print('Visitor retrieved the staff reply OK')
 print('All entry modes and 23 signed-in pages checked, including populated payment records')
