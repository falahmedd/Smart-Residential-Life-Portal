"""Login page, the residence photo tour and the visitor question form."""
from pathlib import Path
import base64
import streamlit as st
import access

ASSETS=Path(__file__).parent/'assets'
SOURCE='https://aurak.ac.ae/life-at-aurak/student-life/residential-halls'


def sign_out():
    st.session_state.clear()
    st.rerun()


def show_login():
    st.markdown('''<style>
    [data-testid="stSidebar"] {display:none}
    .welcome-photo {width:100%;height:570px;object-fit:cover;border-radius:28px;object-position:57% center}
    .welcome-note {background:#FFF1F4;color:#722136;border-radius:18px;padding:16px 20px;margin-top:14px}
    </style>''',unsafe_allow_html=True)
    left,right=st.columns([1,1.25],gap='large')
    with left:
        st.image(str(ASSETS/'aurak_logo.png'),width=180)
        st.markdown('## Welcome home')
        st.write('Choose how you would like to explore Residential Life.')
        current=st.session_state.get('entry_role','student')
        a,b,c=st.columns(3)
        if a.button('Student',icon='🎓',width='stretch',type='primary' if current=='student' else 'secondary'):
            st.session_state['entry_role']='student';st.rerun()
        if b.button('Staff',icon='🗂',width='stretch',type='primary' if current=='staff' else 'secondary'):
            st.session_state['entry_role']='staff';st.rerun()
        if c.button('Visitor',icon='🏡',width='stretch'):
            st.session_state['visitor_mode']=True;st.rerun()
        st.caption('Visitors can explore the halls and ask staff a question without signing in.')
        with st.container(border=True):
            st.markdown('### '+('Student sign in' if current=='student' else 'Staff sign in'))
            login_tab,create_tab=st.tabs(['Sign in','Create student account']) if current=='student' else (st.container(),None)
            with login_tab:
                with st.form(f'login_{current}'):
                    email=st.text_input('Account email',placeholder='Your account email',max_chars=254)
                    password=st.text_input('Password',type='password',max_chars=128)
                    submitted=st.form_submit_button('Sign in',type='primary',width='stretch')
                if submitted:
                    try:
                        person=access.authenticate(email,password,current)
                        st.session_state.clear();st.session_state['auth_user_id']=person['id'];st.rerun()
                    except ValueError as error:st.error(str(error))
            if create_tab is not None:
                with create_tab:
                    with st.form('register_student'):
                        name=st.text_input('Your name',max_chars=80)
                        email_new=st.text_input('Email for your new account',max_chars=254)
                        password_new=st.text_input('New password',type='password',max_chars=128)
                        confirmation=st.text_input('Confirm password',type='password',max_chars=128)
                        create=st.form_submit_button('Create student account',type='primary')
                    if create:
                        if password_new!=confirmation:st.error('The passwords do not match.')
                        else:
                            try:
                                access.register_student(name,email_new,password_new)
                                st.success('Account created. Use the Sign in tab to log in.')
                            except ValueError as error:st.error(str(error))
        with st.expander('Demo sign-in details'):
            st.write('Student: student@example.test · StudentDemo9!')
            st.write('Staff: staff@example.test · StaffDemo9!')
    with right:
        encoded=base64.b64encode((ASSETS/'residence_hall.jpg').read_bytes()).decode()
        st.markdown(f'<img class="welcome-photo" src="data:image/jpeg;base64,{encoded}" alt="AURAK residential hall exterior">',unsafe_allow_html=True)
        st.markdown('<div class="welcome-note"><strong>A place to settle in. A community to belong to.</strong><br>Explore residence life, connect with staff, and make yourself at home.</div>',unsafe_allow_html=True)
        st.caption('Residential-hall photograph: AURAK.')


def require_account():
    person=access.current_user(st.session_state.get('auth_user_id'))
    if person:return person
    if st.session_state.get('visitor_mode'):
        show_visitor();st.stop()
    show_login();st.stop()


def show_visitor():
    with st.sidebar:
        st.image(str(ASSETS/'aurak_logo.png'),width=180)
        st.markdown('### Visitor welcome')
        st.caption('Explore before you apply')
        if st.button('Back to sign in',width='stretch'):sign_out()
        st.divider()
        st.markdown('[Official Residential Halls page]('+SOURCE+')')
        st.write('Residential Life enquiries')
        st.write('srld@aurak.ac.ae')
        st.write('+971 7 246 8995')
    st.markdown('## Picture your life at AURAK')
    st.write('Explore the residences, discover the facilities, and connect with the staff team.')
    gallery,facilities,ask,check=st.tabs(['Photo tour','Rooms & facilities','Ask staff','Check a reply'])
    with gallery:
        st.image(str(ASSETS/'residence_hall.jpg'),caption='AURAK residential halls · Building exterior',width='stretch')
        st.markdown('### Take a look inside')
        photos=[('residence_room.jpg','Sharing room'),('residence_single.jpg','Single room'),
            ('residence_reception.jpg','Reception'),('residence_lounge.jpg','Common lounge'),
            ('residence_laundry.jpg','Laundry room'),('residence_kitchen.webp','Kitchenette')]
        for start in range(0,len(photos),2):
            columns=st.columns(2)
            for col,(filename,caption) in zip(columns,photos[start:start+2]):
                path=ASSETS/filename
                if path.exists():col.image(str(path),caption=caption,width='stretch')
        st.caption('Gallery photos: AURAK Residential Halls. Images illustrate the facilities; room availability is confirmed by SRLD.')
    with facilities:
        st.markdown('### Find your space')
        st.write('AURAK has six residential halls close to campus. Choose from large or small single and sharing rooms, subject to availability.')
        a,b,c=st.columns(3)
        for col,title,copy in [(a,'🛡 Around-the-clock support','Security is available 24/7 in each residential hall.'),
            (b,'☕ Shared spaces','Common lounges are available on each floor.'),
            (c,'🧺 Everyday essentials','Each building has coin-operated laundry facilities.')]:
            with col.container(border=True):st.markdown('#### '+title);st.write(copy)
        st.markdown('### Housing fees · AURAK students')
        st.dataframe([
            {'Room type':'Large single','Fall / Spring (AED)':12100,'Summer (AED)':4235},
            {'Room type':'Small single','Fall / Spring (AED)':11000,'Summer (AED)':3850},
            {'Room type':'Large sharing','Fall / Spring (AED)':6600,'Summer (AED)':2310},
            {'Room type':'Small sharing','Fall / Spring (AED)':5600,'Summer (AED)':1960}],hide_index=True,width='stretch')
        st.caption('Fee snapshot checked on 9 October 2026. Deposit and utilities are additional; non-AURAK rates differ. Confirm the latest fees on the official page.')
        with st.expander('How do I apply or book a tour?',expanded=True):
            st.write('Contact SRLD at srld@aurak.ac.ae or +971 7 246 8995. Housing registration and payment are required; assignments depend on availability.')
        st.link_button('View official information, forms & fees',SOURCE)
    with ask:
        st.markdown('### A question? We are here to help.')
        st.write('Submit your question here. Signed-in staff can review it and reply in this app.')
        st.caption('Your question is stored in this portal for staff to answer. It is not sent by email.')
        with st.form('visitor_question',clear_on_submit=True):
            a,b=st.columns(2)
            name=a.text_input('Your name',max_chars=80)
            email=b.text_input('Contact email (optional)',max_chars=254)
            topic=st.selectbox('What would you like to ask about?',['Housing registration','Rooms and facilities','Tours and visits','Fees','Other'])
            question=st.text_area('Your question',max_chars=2000,placeholder='For example: Can I arrange a tour of the residential halls?')
            consent=st.checkbox('I agree to share this question and the details I entered with the staff team.')
            submitted=st.form_submit_button('Send question to staff',type='primary')
        if submitted:
            try:
                if st.session_state.get('visitor_questions_sent',0)>=5:raise ValueError('You have sent five questions in this session. Please check your existing replies.')
                reference=access.submit_inquiry(name,email,topic,question,consent)
                st.session_state['last_visitor_reference']=reference
                st.session_state['visitor_questions_sent']=st.session_state.get('visitor_questions_sent',0)+1
                st.success('Your question is saved in the staff inbox.')
            except ValueError as error:st.error(str(error))
        reference=st.session_state.get('last_visitor_reference')
        if reference:
            st.markdown('**Save your private reference code:**')
            st.code(reference,language=None)
            st.caption('Use this code in Check a reply. Anyone with the code can read that question and its response, so keep it private.')
    with check:
        st.markdown('### Check your staff response')
        with st.form('check_visitor_reply'):
            reference=st.text_input('Private reference code',value=st.session_state.get('last_visitor_reference',''),max_chars=36)
            submitted=st.form_submit_button('Check reply',type='primary')
        if submitted:
            inquiry=access.inquiry_by_reference(reference)
            if not inquiry:st.warning('No question was found with that code. Check the full code and try again.')
            else:
                with st.container(border=True):
                    st.write(f"**Status:** {inquiry['status']} · **Topic:** {inquiry['topic']}")
                    st.write('**Your question**');st.write(inquiry['question'])
                    st.write('**Staff response**')
                    if inquiry['reply']:st.write(inquiry['reply'])
                    else:st.info('Your question is awaiting a staff response. Check back later.')
                    st.caption('Last updated: '+inquiry['updated_at']+' (Dubai time)')
    st.divider()
    st.caption('Source: AURAK Residential Halls page, checked 9 October 2026.')


def show_staff_inquiries(staff_id):
    st.markdown('### Visitor questions')
    st.write('Review visitor enquiries and write a reply they can retrieve using their private reference code.')
    inquiries=access.staff_inquiries(staff_id)
    if not inquiries:st.info('No visitor questions yet.');return
    status=st.selectbox('Filter visitor questions',['All','New','Under review','Answered','Closed'])
    filtered=[q for q in inquiries if status=='All' or q['status']==status]
    if not filtered:st.info('No questions match this filter.');return
    st.dataframe([{k:q[k] for k in ('id','name','topic','status','created_at')} for q in filtered],hide_index=True,width='stretch')
    item=st.selectbox('Select visitor question',filtered,format_func=lambda q:f"#{q['id']} · {q['name']} · {q['topic']}")
    with st.container(border=True):
        st.write('**Question**');st.write(item['question'])
        st.caption('Contact email: '+(item['email'] or 'Not provided'))
    with st.form(f"reply_visitor_{item['id']}"):
        reply=st.text_area('Staff reply',value=item['reply'],max_chars=4000)
        status=st.selectbox('Update status',['Under review','Answered','Closed'],index=['Under review','Answered','Closed'].index(item['status']) if item['status']!='New' else 0)
        save=st.form_submit_button('Save staff reply',type='primary')
    if save:
        try:
            access.reply_to_inquiry(staff_id,item['id'],reply,status)
            st.success('Reply saved. The visitor can read it using their reference code.');st.rerun()
        except (ValueError,PermissionError) as error:st.error(str(error))
    st.caption('Replies are stored in the app; no email is sent automatically.')
