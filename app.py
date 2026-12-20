"""Main Streamlit app: the student and staff pages for the Residential Life portal."""
from datetime import date, datetime, time
import html

import streamlit as st
import db
import ai_service
import access
import public_portal
import payment_ui
import site_guide
from pathlib import Path
from zoneinfo import ZoneInfo


st.set_page_config(
    page_title="AURAK Residential Life",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)


# --- database setup ---

db.initialize()
db.initialize_extended()
db.initialize_upgrade()
db.initialize_payments()
access.initialize()


# --- page styling ---

st.markdown("""
<style>
.portal-banner {
    background: linear-gradient(110deg,#A30E29,#C31B3C);
    color: white;
    padding: 1.6rem 2rem;
    border-radius: 24px;
    margin-bottom: 1.6rem;
    box-shadow: 0 8px 24px #b3122f18
}

.portal-banner h1 {
    color: white;
    margin: 0;
    font-size: 2rem;
    letter-spacing: -.03em
}

.portal-banner p {
    color: #FFF1F4;
    margin: .5rem 0 0
}

.portal-kicker {
    font-size: .75rem;
    letter-spacing: .16em;
    font-weight: 700;
    margin-bottom: .5rem
}

[data-testid="stMetric"] {
    background: #fff;
    border: 1px solid #F0D9DF;
    border-radius: 20px;
    padding: 1rem
}

[data-testid="stSidebar"] {
    background: #FFF5F6;
    border-right: 1px solid #F2DDE2
}

[data-testid="stSidebar"] button {
    border-radius: 999px!important;
    min-height: 44px;
    text-align: left;
    justify-content: flex-start;
    transition: background .15s,box-shadow .15s
}

[data-testid="stSidebar"] button[kind="secondary"] {
    background: white;
    color: #692234;
    border: 1px solid #EDD4DB
}

[data-testid="stSidebar"] button[kind="primary"] {
    background: #B3122F;
    color: white;
    border: 1px solid #B3122F;
    box-shadow: 0 4px 12px #b3122f28
}

[data-testid="stSidebar"] button:hover {
    box-shadow: 0 4px 14px #b3122f26
}

button {
    border-radius: 16px!important
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 20px
}

[data-testid="stChatMessage"] {
    border-radius: 20px
}

a {
    color: #A30E29
}
</style>

<div class="portal-banner">
    <div class="portal-kicker">AURAK · STUDENT RESIDENTIAL LIFE</div>
    <h1>Your home. Your community.</h1>
    <p>A little less paperwork. A little more campus life.</p>
</div>
""", unsafe_allow_html=True)


# --- accounts and sidebar navigation ---

account = public_portal.require_account()

with st.sidebar:
    st.image(str(Path(__file__).parent / "assets" / "aurak_logo.png"), width=200)
    st.caption("RESIDENTIAL LIFE PORTAL")

    st.markdown(f"**{account['name']}**")
    st.caption(account['role'].title()+" portal")
    if st.button("Sign out",width="stretch"):
        public_portal.sign_out()

    st.divider()

    pages = (
        [
            "Home",
            "Housing registration",
            "Housing fees & payments",
            "Maintenance request",
            "My requests",
            "RA and Hall Council",
            "Roommate matcher",
            "Community matches",
            "Events",
            "FAQ help"
        ]
        if account["role"] == "student"
        else
        [
            "Dashboard",
            "Service requests",
            "Housing applications",
            "Housing fees & payments",
            "RA and Hall Council",
            "Roommate management",
            "Community matches",
            "Events management",
            "Announcements",
            "Analytics",
            "Visitor questions",
            "FAQ management",
            "AI settings"
        ]
    )

    icons = {
        "Home": "🏠",
        "Dashboard": "🏠",
        "Housing registration": "🛏",
        "Housing applications": "🛏",
        "Housing fees & payments": "💳",
        "Maintenance request": "🛠",
        "My requests": "📋",
        "Service requests": "📋",
        "RA and Hall Council": "⭐",
        "Roommate matcher": "🤝",
        "Roommate management": "🤝",
        "Community matches": "♡",
        "Events": "📅",
        "Events management": "📅",
        "FAQ help": "💬",
        "Visitor questions": "📨",
        "FAQ management": "💬",
        "Announcements": "📣",
        "Analytics": "📊",
        "AI settings": "⚙"
    }

    nav_key = f"page_{account['id']}"

    if nav_key not in st.session_state:
        st.session_state[nav_key] = pages[0]

    for name in pages:
        if st.button(
            f"{icons[name]}  {name}",
            key=f"nav_{account['id']}_{name}",
            width="stretch",
            type="primary"
            if st.session_state[nav_key] == name
            else "secondary"
        ):
            st.session_state[nav_key] = name
            st.rerun()

    page = st.session_state[nav_key]

    st.divider()

    st.caption(
        "AI connected"
        if ai_service.available()
        else "Source answers available · AI not connected"
    )


uid = account["id"]


# --- helper functions ---

def chat_matches(question):
    # used when the AI is off (or fails): top portal guide answers + top FAQ answers
    return site_guide.search(question)[:2] + db.search_faq(question)[:2]


def action(callback, message):
    try:
        result = callback()
        st.success(message.format(result=result))
        return True

    except (ValueError, PermissionError) as error:
        st.error(str(error))
        return False


def metrics(counts):
    columns = st.columns(len(counts))

    for column, (label, value) in zip(columns, counts.items()):
        column.metric(label, value)


# ===== STUDENT PORTAL =====

if account["role"] == "student":

    st.subheader(f"Student portal · {account['name']}")

    # --- home ---

    if page == "Home":

        st.markdown("## Welcome to AURAK Residential Life")

        st.write(
            "Your central portal for housing, maintenance, community activities, "
            "and residential life services."
        )

        st.image(
            str(Path(__file__).parent / "assets" / "residence_hall.jpg"),
            caption="AURAK Residential Halls",
            width="stretch"
        )

        st.markdown("### Your Residential Life")

        col1, col2 = st.columns(2)

        with col1:
            st.image(
                str(Path(__file__).parent / "assets" / "residence_room.jpg"),
                caption="Residence Room",
                width="stretch"
            )

        with col2:
            st.image(
                str(Path(__file__).parent / "assets" / "residence_reception.jpg"),
                caption="Residence Reception",
                width="stretch"
            )

        st.divider()

        metrics(db.dashboard_counts(uid))

        st.markdown("### Announcements")

        for notice in db.announcements()[:5]:
            st.info(notice["message"])

        st.markdown("### What can I do here?")

        st.write(
            "Use the menu to apply for housing, view housing fees, make a "
            "simulated payment, report a maintenance issue, track requests, "
            "explore events, or complete the roommate questionnaire."
        )

    # --- housing registration ---

    elif page == "Housing registration":

        st.markdown("### Apply for university residence")

        with st.form("housing", clear_on_submit=True):

            a, b = st.columns(2)

            student_number = a.text_input("Student ID")

            email = a.text_input("University email")

            residence = a.selectbox(
                "Residence group",
                ["Female", "Male"]
            )

            semester = b.selectbox(
                "Semester",
                [
                    "Fall 2026",
                    "Spring 2027",
                    "Summer 2027"
                ]
            )

            room_type = b.selectbox(
                "Preferred room type",
                list(db.HOUSING_ROOM_TYPES) + ["No preference"]
            )

            note = st.text_area(
                "Accessibility or other requirements (optional)"
            )

            confirm = st.checkbox(
                "I confirm that the information I entered is correct."
            )

            send = st.form_submit_button(
                "Submit housing application",
                type="primary"
            )

        if send:

            if not confirm:

                st.error(
                    "Please confirm the information before submitting."
                )

            else:

                action(
                    lambda: db.housing_apply(
                        uid,
                        student_number,
                        email,
                        residence,
                        semester,
                        room_type,
                        note
                    ),
                    "Housing application #{result} submitted."
                )

        mine = db.housing_records(uid)

        if mine:

            st.markdown("### My housing applications")

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "semester",
                            "residence_group",
                            "room_type",
                            "status",
                            "created_at"
                        )
                    }
                    for x in mine
                ],
                hide_index=True,
                width="stretch"
            )

    # --- housing fees and payments ---

    elif page == "Housing fees & payments":
        payment_ui.render(uid,staff=False)

    elif page == "Maintenance request":

        st.markdown("### Report a maintenance issue")

        with st.form(
            "maintenance",
            clear_on_submit=True
        ):

            a, b = st.columns(2)

            building = a.selectbox(
                "Building",
                list(db.BUILDINGS)
            )

            room = a.text_input(
                "Room number"
            )

            issue = b.selectbox(
                "Issue type",
                [
                    "Suggest a category",
                    "Air Conditioning",
                    "Plumbing",
                    "Electrical",
                    "Internet",
                    "Furniture",
                    "Other"
                ]
            )

            urgency = b.selectbox(
                "Urgency",
                [
                    "Normal",
                    "High"
                ]
            )

            description = st.text_area(
                "Describe the issue",
                max_chars=2000
            )

            send = st.form_submit_button(
                "Submit maintenance request",
                type="primary"
            )

        if send:

            if not room.strip() or not description.strip():

                st.error(
                    "Enter a room number and issue description."
                )

            else:

                category = (
                    db.classify_maintenance(description)
                    if issue == "Suggest a category"
                    else issue
                )

                detail = (
                    f"{building} / Room {room.strip()} · "
                    f"Suggested issue: {category}\n"
                    f"{description.strip()}"
                )

                if action(
                    lambda: db.submit_request(
                        uid,
                        "Maintenance",
                        f"{category} in Room {room.strip()}",
                        detail,
                        urgency
                    ),
                    "Maintenance request #{result} submitted. "
                    "Staff will review the category and urgency."
                ):

                    st.caption(
                        f"Selected priority: {urgency}. "
                        "Staff can update it after review."
                    )

    # --- my requests ---

    elif page == "My requests":

        st.markdown("### Track requests and applications")

        requests = db.student_requests(uid)

        if requests:

            selected = st.multiselect(
                "Filter request status",
                db.STATUSES
            )

            for item in requests:

                if selected and item["status"] not in selected:
                    continue

                with st.expander(
                    f"#{item['id']} · {item['category']} · "
                    f"{item['subject']} — {item['status']}"
                ):

                    st.write(
                        f"**Priority:** {item['priority']} · "
                        f"**Submitted:** {item['created_at']} · "
                        f"**Updated:** {item['updated_at']}"
                    )

                    st.write(
                        item["description"]
                    )

        else:

            st.info(
                "No service requests yet."
            )

        housing = db.housing_records(uid)

        leadership = db.leadership_records(uid)

        if housing:

            st.dataframe(
                [
                    {
                        "ID": x["id"],
                        "Type": "Housing",
                        "Status": x["status"]
                    }
                    for x in housing
                ],
                hide_index=True
            )

        if leadership:

            st.dataframe(
                [
                    {
                        "ID": x["id"],
                        "Type": x["program"],
                        "Status": x["status"]
                    }
                    for x in leadership
                ],
                hide_index=True
            )

    # --- RA and Hall Council ---

    elif page == "RA and Hall Council":

        st.markdown("### Leadership applications")

        with st.form(
            "leadership",
            clear_on_submit=True
        ):

            program = st.radio(
                "Apply for",
                [
                    "Resident Assistant",
                    "Hall Council"
                ],
                horizontal=True
            )

            student_number = st.text_input(
                "Student ID"
            )

            year = st.selectbox(
                "Academic year",
                [
                    "Freshman",
                    "Sophomore",
                    "Junior",
                    "Senior"
                ]
            )

            statement = st.text_area(
                "Why are you interested in this role?"
            )

            experience = st.text_area(
                "Relevant experience or skills (optional)"
            )

            send = st.form_submit_button(
                "Submit application",
                type="primary"
            )

        if send:

            action(
                lambda: db.leadership_apply(
                    uid,
                    program,
                    student_number,
                    year,
                    statement,
                    experience
                ),
                "{result} is your application reference."
            )

        mine = db.leadership_records(uid)

        if mine:

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "program",
                            "academic_year",
                            "status",
                            "created_at"
                        )
                    }
                    for x in mine
                ],
                hide_index=True,
                width="stretch"
            )

    # --- roommate matcher ---

    elif page == "Roommate matcher":

        st.markdown("### Find your campus companion")

        st.write(
            "Tell us what makes a comfortable home for you. "
            "Staff will review your preferences and approve a match."
        )

        existing = db.my_profile(uid)

        step_key = f"quiz_step_{uid}"
        draft_key = f"quiz_draft_{uid}"

        if draft_key not in st.session_state:
            st.session_state[draft_key] = dict(existing or {})

        draft = st.session_state[draft_key]

        step = min(3, max(0, st.session_state.get(step_key, 0)))

        st.progress(
            (step + 1) / 4,
            text=f"Step {step + 1} of 4 · "
                 + [
                     "Your profile",
                     "Your goals",
                     "Your daily rhythm",
                     "Your comfort & consent"
                 ][step]
        )

        def pick(label, options, field):

            return st.selectbox(
                label,
                options,
                index=options.index(
                    draft[field]
                )
                if draft.get(field) in options
                else 0,
                key=f"quiz_{uid}_{field}"
            )

        with st.form(
            f"quiz_{uid}_{step}"
        ):

            values = {}

            if step == 0:

                values["residence_group"] = pick(
                    "Residence group",
                    [
                        "Female",
                        "Male"
                    ],
                    "residence_group"
                )

                values["room_type"] = pick(
                    "Shared room preference",
                    list(db.ROOMMATE_ROOM_TYPES),
                    "room_type"
                )

                st.caption(
                    "Matching groups are subject to staff approval "
                    "and actual room availability."
                )

                st.markdown("#### A little about you")
                st.caption("These details help students discover shared interests. "
                           "Nationality is optional and is not used to calculate compatibility.")
                values["nationality"] = st.selectbox(
                    "Nationality (optional)",
                    ["Prefer not to say", "Emirati", "Other GCC", "Other Arab",
                     "South Asian", "East / Southeast Asian", "African",
                     "European", "North American", "South American", "Other"],
                    index=(["Prefer not to say", "Emirati", "Other GCC", "Other Arab",
                            "South Asian", "East / Southeast Asian", "African",
                            "European", "North American", "South American", "Other"]
                           .index(draft.get("nationality"))
                           if draft.get("nationality") in
                           ["Prefer not to say", "Emirati", "Other GCC", "Other Arab",
                            "South Asian", "East / Southeast Asian", "African",
                            "European", "North American", "South American", "Other"]
                           else 0),
                    key=f"quiz_{uid}_nationality"
                )
                values["languages"] = st.multiselect(
                    "Languages you speak",
                    ["Arabic", "English", "Hindi", "Urdu", "Malayalam", "Tamil",
                     "Tagalog", "French", "Spanish", "Mandarin", "Other"],
                    default=draft.get("languages", []),
                    key=f"quiz_{uid}_languages"
                )
                values["hobbies"] = st.multiselect(
                    "Hobbies",
                    ["Reading", "Gaming", "Cooking", "Photography", "Drawing",
                     "Music", "Watching films", "Travel", "Gardening", "Crafts",
                     "Fitness", "Walking", "Dancing", "Volunteering"],
                    default=draft.get("hobbies", []),
                    key=f"quiz_{uid}_hobbies"
                )
                values["interests"] = st.multiselect(
                    "Interests",
                    ["Technology", "Artificial intelligence", "Business",
                     "Science", "Art and design", "Culture", "History",
                     "Environment", "Fashion", "Sports", "Current affairs",
                     "Entrepreneurship", "Community service"],
                    default=draft.get("interests", []),
                    key=f"quiz_{uid}_interests"
                )
                values["passions"] = st.multiselect(
                    "Personal pursuits and passions",
                    ["Learning new skills", "Building projects", "Starting a business",
                     "Creative expression", "Helping others", "Research",
                     "Personal development", "Competitive sports", "Leadership",
                     "Sustainability", "Exploring new cultures"],
                    default=draft.get("passions", []),
                    key=f"quiz_{uid}_passions"
                )
                values["major"] = st.text_input(
                    "Major / field of study (optional)",
                    value=draft.get("major", ""),
                    max_chars=80,
                    key=f"quiz_{uid}_major"
                )

                values["study"] = pick(
                    "Where do you study best?",
                    [
                        "Quiet room",
                        "Background noise is okay",
                        "I usually study outside"
                    ],
                    "study"
                )

            elif step == 1:
                st.markdown("#### Your academic and personal goals")
                values["study_goals"] = st.selectbox(
                    "What best describes your current focus?",
                    ["Academic excellence", "Building practical experience",
                     "Research and innovation", "Career preparation",
                     "Personal development", "A balanced mix"],
                    index=(["Academic excellence", "Building practical experience",
                            "Research and innovation", "Career preparation",
                            "Personal development", "A balanced mix"]
                           .index(draft.get("study_goals"))
                           if draft.get("study_goals") in
                           ["Academic excellence", "Building practical experience",
                            "Research and innovation", "Career preparation",
                            "Personal development", "A balanced mix"] else 0),
                    key=f"quiz_{uid}_study_goals"
                )
                values["weekend"] = st.selectbox(
                    "How do you usually spend weekends?",
                    ["Mostly relaxing", "Studying or working on projects",
                     "Sports and outdoor activities", "Social activities",
                     "Exploring / going out", "A mix of activities"],
                    index=(["Mostly relaxing", "Studying or working on projects",
                            "Sports and outdoor activities", "Social activities",
                            "Exploring / going out", "A mix of activities"]
                           .index(draft.get("weekend"))
                           if draft.get("weekend") in
                           ["Mostly relaxing", "Studying or working on projects",
                            "Sports and outdoor activities", "Social activities",
                            "Exploring / going out", "A mix of activities"] else 0),
                    key=f"quiz_{uid}_weekend"
                )
                st.info("Your goals and routines are used as conversation starters and "
                        "light compatibility signals, not as measures of academic ability.")

            elif step == 2:

                values["sleep"] = pick(
                    "When do you usually sleep?",
                    [
                        "Early sleeper",
                        "Late sleeper",
                        "Flexible"
                    ],
                    "sleep"
                )

                values["wake"] = pick(
                    "When do you usually wake up?",
                    [
                        "Early riser",
                        "Late riser",
                        "Flexible"
                    ],
                    "wake"
                )

                values["social"] = pick(
                    "How often do you like to socialize?",
                    [
                        "Rarely",
                        "Sometimes",
                        "Often"
                    ],
                    "social"
                )

                values["guests"] = pick(
                    "How often do you meet visitors in permitted common areas?",
                    [
                        "Never",
                        "Rarely",
                        "Sometimes",
                        "Often"
                    ],
                    "guests"
                )

                st.caption(
                    "The SRLD FAQ says guests may use common areas; "
                    "they may not enter resident rooms."
                )

            elif step == 3:

                values["cleanliness"] = st.slider(
                    "How important is tidiness?",
                    1,
                    5,
                    int(
                        draft.get(
                            "cleanliness",
                            4
                        )
                    )
                )

                values["noise"] = pick(
                    "Your ideal noise level",
                    [
                        "Quiet",
                        "Moderate",
                        "Lively"
                    ],
                    "noise"
                )

                values["smoking"] = pick(
                    "Would you prefer a roommate who smokes?",
                    ["No", "Yes"],
                    "smoking"
                )
                values["temperature"] = st.selectbox(
                    "Preferred room temperature",
                    ["Cool", "Moderate", "Warm", "No preference"],
                    index=(["Cool", "Moderate", "Warm", "No preference"].index(
                        draft.get("temperature")) if draft.get("temperature") in
                        ["Cool", "Moderate", "Warm", "No preference"] else 3),
                    key=f"quiz_{uid}_temperature"
                )
                values["shared_space"] = st.selectbox(
                    "How should shared spaces be managed?",
                    ["Clean as we go", "Take turns with chores",
                     "Agree on a flexible routine", "Discuss together"],
                    index=(["Clean as we go", "Take turns with chores",
                            "Agree on a flexible routine", "Discuss together"].index(
                        draft.get("shared_space")) if draft.get("shared_space") in
                        ["Clean as we go", "Take turns with chores",
                         "Agree on a flexible routine", "Discuss together"] else 0),
                    key=f"quiz_{uid}_shared_space"
                )
                values["communication"] = st.selectbox(
                    "Preferred roommate communication",
                    ["Direct and open", "Friendly and casual",
                     "Quiet / minimal", "Discuss important things as needed"],
                    index=(["Direct and open", "Friendly and casual",
                            "Quiet / minimal", "Discuss important things as needed"].index(
                        draft.get("communication")) if draft.get("communication") in
                        ["Direct and open", "Friendly and casual", "Quiet / minimal",
                         "Discuss important things as needed"] else 0),
                    key=f"quiz_{uid}_communication"
                )

                consent = st.checkbox(
                    "I agree to use my questionnaire answers for "
                    "staff-reviewed matching."
                )

                public_consent = st.checkbox(
                    "Show my name with my approved roommate on the "
                    "community board.",
                    value=bool(
                        draft.get(
                            "public_consent",
                            False
                        )
                    )
                )

                ai_consent = st.checkbox(
                    "Allow my anonymous lifestyle answers to be sent "
                    "to the selected OpenRouter model for matching advice.",
                    value=bool(
                        draft.get(
                            "ai_consent",
                            False
                        )
                    )
                )

                st.caption(
                    "Your email, room number, name and nationality are not sent "
                    "to the AI matching advisor. AI processing is optional. "
                    "Staff review every suggested match."
                )

            left, right = st.columns(2)

            back = left.form_submit_button(
                "Back",
                disabled=step == 0
            )

            next_step = right.form_submit_button(
                "Submit my preferences"
                if step == 3
                else "Continue →",
                type="primary"
            )

        if back or next_step:

            draft.update(values)

            if back:

                st.session_state[step_key] = step - 1
                st.rerun()

            elif step < 3:

                st.session_state[step_key] = step + 1
                st.rerun()

            else:

                if action(
                    lambda: db.save_profile(
                        uid,
                        draft,
                        consent,
                        public_consent,
                        ai_consent
                    ),
                    "Questionnaire submitted. "
                    "Your match is waiting for staff review."
                ):

                    draft.update(
                        public_consent=public_consent,
                        ai_consent=ai_consent
                    )

        if existing:
            saved_profile = db.my_profile(uid) or existing
            st.markdown("#### Your roommate profile")
            with st.container(border=True):
                st.caption(
                    f"{saved_profile.get('major') or 'Major not provided'} · "
                    f"{saved_profile.get('nationality') or 'Nationality not provided'}"
                )
                for title, field in [
                    ("Hobbies", "hobbies"),
                    ("Interests", "interests"),
                    ("Passions", "passions"),
                    ("Languages", "languages"),
                ]:
                    values_for_field = saved_profile.get(field, [])
                    if values_for_field:
                        st.markdown(f"**{title}:** " + " · ".join(values_for_field))

            st.markdown("#### Your matching journey")

            st.success(
                "Questionnaire received · Staff review · Match release"
            )

            approved = db.assignments(uid)

            if not approved:

                st.info(
                    "Your preferences are saved. Your roommate will appear "
                    "here after staff approval and the release time."
                )

            for assignment in approved:

                other = (
                    assignment["second_name"]
                    if assignment["first_user_id"] == uid
                    else assignment["first_name"]
                )

                with st.container(border=True):

                    st.markdown(
                        f"#### 🤝 Meet {other}"
                    )

                    st.write(
                        f"Room {assignment['room']} · Approved by staff"
                    )

                    st.metric(
                        "Questionnaire compatibility",
                        f"{assignment['score']}%"
                    )

                    st.caption(
                        "Compatibility is an answer-similarity score, "
                        "not a guarantee of a successful pairing."
                    )

        st.caption(
            "Changing your answers returns an existing assignment "
            "to staff review."
        )

    # --- community matches ---

    elif page == "Community matches":

        st.markdown("### Our community connections")

        board = db.community_matches(uid)

        if not board:

            st.info(
                "Approved pairs will appear here after release, "
                "when both students choose to share their names."
            )

        for pair in board:

            with st.container(border=True):

                st.write(
                    f"🤝 **{pair['student_1']} & {pair['student_2']}** "
                    "· Staff-approved pair"
                )

    # --- events ---

    elif page == "Events":

        st.markdown("### Residential events")

        for event in db.events_for_student(uid):

            with st.container(border=True):

                st.write(
                    f"**{event['title']}** · {event['event_date']} · "
                    f"{event['taken']}/{event['capacity']} places"
                )

                joined = bool(
                    event["joined"]
                )

                full = (
                    event["taken"] >= event["capacity"]
                )

                # events that already started cannot take new RSVPs
                ended = event["event_date"] <= db.timestamp()[:16].replace("T", " ")

                if st.button(
                    "Cancel my RSVP"
                    if joined
                    else "RSVP",
                    key=f"event_{event['id']}",
                    disabled=(full or ended) and not joined
                ):

                    if action(
                        lambda: db.change_rsvp(
                            uid,
                            event["id"],
                            not joined
                        ),
                        "{result}"
                    ):

                        st.rerun()

                if ended and not joined:

                    st.caption(
                        "This event has already taken place."
                    )

                elif full and not joined:

                    st.caption(
                        "This event is full."
                    )

    # --- FAQ help ---

    elif page == "FAQ help":

        st.markdown("### Ask Residential Life")

        st.write(
            "Questions about housing, fees, check-in or life in the halls? "
            "Start here."
        )

        chat_key = f"faq_chat_{uid}"

        if chat_key not in st.session_state:
            st.session_state[chat_key] = [{
                "role": "assistant",
                "text": "Hi! I'm your Residential Life virtual assistant. How can I help you today?",
                "sources": [],
                "timestamp": datetime.now(ZoneInfo("Asia/Dubai")).strftime("%H:%M")
            }]

        st.caption(
            "The virtual assistant searches staff-approved SRLD answers and can "
            "also explain how to use this portal. "
            "Check linked source answers for official policy details."
            if ai_service.available()
            else
            "The assistant can search the approved source answers and the portal guide. "
            "AI is not connected, so responses use keyword matches only."
        )

        # small floating chat button so the chat stays separate from the FAQ list
        # (st.chat_input would stick to the bottom of the whole page)
        st.markdown("""
        <style>
        div[data-testid="stPopover"] {
            position: fixed !important;
            right: 22px !important;
            bottom: 22px !important;
            z-index: 9999 !important;
            width: auto !important;
        }
        div[data-testid="stPopover"] > button {
            background: linear-gradient(120deg,#A30E29,#C31B3C) !important;
            color: white !important;
            border: 0 !important;
            border-radius: 999px !important;
            box-shadow: 0 8px 26px rgba(80,12,30,.28) !important;
            padding: .75rem 1.15rem !important;
            font-weight: 700 !important;
        }
        div[data-testid="stPopoverBody"] {
            width: min(370px, calc(100vw - 32px)) !important;
            max-height: 68vh !important;
            overflow-y: auto !important;
            border: 1px solid #EAD4DA !important;
            border-radius: 20px !important;
            box-shadow: 0 14px 42px rgba(40,10,20,.22) !important;
            background: #FFFCFD !important;
        }
        .chat-head {
            background: linear-gradient(110deg,#A30E29,#C31B3C);
            color: white; padding: 12px 14px; border-radius: 13px;
            font-weight: 700; margin-bottom: 12px;
        }
        .chat-line { display:flex; gap:8px; margin:10px 0; align-items:flex-end; }
        .chat-line.user { justify-content:flex-end; }
        .chat-avatar {
            width:27px; height:27px; border-radius:50%; display:flex;
            align-items:center; justify-content:center; flex:0 0 27px;
            background:#F4E2E7; color:#A30E29; font-size:14px;
        }
        .chat-line.user .chat-avatar { background:#E9E2F5; color:#68409A; }
        .chat-bubble {
            max-width:82%; padding:10px 12px; border-radius:15px;
            background:#F3F1F2; color:#30252A; font-size:14px;
            line-height:1.45; overflow-wrap:anywhere;
        }
        .chat-line.user .chat-bubble {
            background:#A30E29; color:white; border-bottom-right-radius:5px;
        }
        .chat-line.assistant .chat-bubble { border-bottom-left-radius:5px; }
        .chat-time { font-size:10px; color:#8A777E; margin:3px 4px 0; }
        </style>
        """, unsafe_allow_html=True)

        with st.popover("💬 Virtual assistant", help="Open the Residential Life chat assistant"):
            st.markdown('<div class="chat-head">✦ Virtual assistant · Residential Life</div>',
                        unsafe_allow_html=True)
            with st.container(height=310, border=False):
                for message in st.session_state[chat_key]:
                    role = message.get("role", "assistant")
                    is_user = role == "user"
                    avatar = "●" if is_user else "🤖"
                    label = "You" if is_user else "Assistant"
                    safe_text = html.escape(str(message.get("text", ""))).replace("\\n", "<br>")
                    stamp = html.escape(message.get("timestamp", ""))
                    st.markdown(
                        f'<div class="chat-line {"user" if is_user else "assistant"}">'
                        f'{"<div class=chat-avatar>🤖</div>" if not is_user else ""}'
                        f'<div><div class="chat-bubble">{safe_text}</div>'
                        f'<div class="chat-time">{label} · {stamp}</div></div>'
                        f'{"<div class=chat-avatar>👤</div>" if is_user else ""}'
                        f'</div>',
                        unsafe_allow_html=True
                    )
                    for source in message.get("sources", []):
                        with st.expander(
                            f"Portal guide · {source['question']}"
                            if source.get("guide")
                            else f"Source #{source['id']} · {source['question']}"
                        ):
                            st.write(source["answer"])
                            st.caption(
                                f"SRLD FAQs PDF · page {source['source_page']}"
                                if source.get("source_page")
                                else "Portal guide"
                                if source.get("guide")
                                else "Staff-approved entry"
                            )

            with st.form(f"faq_chat_form_{uid}", clear_on_submit=True):
                prompt = st.text_input(
                    "Message",
                    placeholder="Type a message…",
                    max_chars=1000,
                    label_visibility="collapsed"
                )
                send_col, clear_col = st.columns([3, 1])
                submitted = send_col.form_submit_button("Send ➤", type="primary",
                                                        use_container_width=True)
                clear = clear_col.form_submit_button("Clear")

            if clear:
                st.session_state[chat_key] = [{
                    "role": "assistant",
                    "text": "Conversation cleared. What can I help you with?",
                    "sources": [],
                    "timestamp": datetime.now(ZoneInfo("Asia/Dubai")).strftime("%H:%M")
                }]
                st.rerun()

            if submitted and prompt.strip():
                now_label = datetime.now(ZoneInfo("Asia/Dubai")).strftime("%H:%M")
                st.session_state[chat_key].append({
                    "role": "user", "text": prompt.strip(),
                    "sources": [], "timestamp": now_label
                })
                try:
                    if ai_service.available():
                        with st.spinner("Looking that up…"):
                            result = ai_service.answer_faq(
                                prompt.strip(), db.faqs(), site_guide.GUIDE
                            )
                        response = {
                            "role": "assistant",
                            "text": result["answer"],
                            "sources": result["sources"]
                        }
                    else:
                        found = chat_matches(prompt.strip())
                        response = {
                            "role": "assistant",
                            "text": (
                                "I found these answers for you."
                                if found else
                                "I couldn't find a matching answer. "
                                "Please browse the FAQ topics or contact srld@aurak.ac.ae."
                            ),
                            "sources": found
                        }
                except ai_service.AIError as error:
                    response = {
                        "role": "assistant",
                        "text": str(error),
                        "sources": chat_matches(prompt.strip())
                    }
                response["timestamp"] = datetime.now(
                    ZoneInfo("Asia/Dubai")
                ).strftime("%H:%M")
                st.session_state[chat_key].append(response)
                st.rerun()

        st.markdown(
            "#### Browse the source answers"
        )

        topic = st.selectbox(
            "FAQ topic",
            sorted(
                {
                    x["category"]
                    for x in db.faqs()
                }
            )
        )

        for item in db.faqs():

            if item["category"] == topic:

                with st.expander(
                    item["question"]
                ):

                    st.write(
                        item["answer"]
                    )

        st.download_button(
            "Download the SRLD FAQ source",
            Path(__file__).with_name(
                "SRLD_FAQs_and_Answers.pdf"
            ).read_bytes(),
            file_name="SRLD_FAQs_and_Answers.pdf",
            mime="application/pdf"
        )


# ===== STAFF PORTAL =====

else:

    st.subheader(
        "Residential Life staff portal"
    )

    # --- dashboard ---

    if page == "Dashboard":

        metrics(
            db.dashboard_counts(
                uid,
                staff=True
            )
        )

        recent = db.staff_requests(
            uid
        )[:5]

        if recent:

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "student_name",
                            "category",
                            "subject",
                            "status"
                        )
                    }
                    for x in recent
                ],
                hide_index=True,
                width="stretch"
            )

        else:

            st.info(
                "No requests submitted yet."
            )

    # --- service requests ---

    elif page == "Service requests":

        st.markdown(
            "### Review and route requests"
        )

        a, b = st.columns(2)

        category = a.selectbox(
            "Filter service",
            [
                "All",
                *db.CATEGORIES
            ]
        )

        status = b.selectbox(
            "Filter status",
            [
                "All",
                *db.STATUSES
            ]
        )

        items = db.staff_requests(
            uid,
            None if category == "All" else category,
            None if status == "All" else status
        )

        if not items:

            st.info(
                "No requests match these filters."
            )

        else:

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "student_name",
                            "category",
                            "subject",
                            "status",
                            "priority",
                            "created_at"
                        )
                    }
                    for x in items
                ],
                hide_index=True,
                width="stretch"
            )

            chosen = st.selectbox(
                "Select request",
                items,
                format_func=lambda x:
                    f"#{x['id']} · {x['student_name']} · {x['subject']}"
            )

            st.write(
                f"**Details:** {chosen['description']}"
            )

            st.write(
                f"**Currently routed to:** "
                f"{chosen['assigned_to']}"
            )

            with st.form(
                f"request_{chosen['id']}"
            ):

                new_status = st.selectbox(
                    "Status",
                    db.STATUSES,
                    index=db.STATUSES.index(
                        chosen["status"]
                    )
                )

                priority = st.selectbox(
                    "Priority",
                    db.PRIORITIES,
                    index=db.PRIORITIES.index(
                        chosen["priority"]
                    )
                )

                routes = [
                    "Awaiting assignment",
                    "Housing Office",
                    "Maintenance Team",
                    "IT Support",
                    "Residential Life Manager"
                ]

                route = st.selectbox(
                    "Route to",
                    routes,
                    index=routes.index(
                        chosen["assigned_to"]
                    )
                    if chosen["assigned_to"] in routes
                    else 0
                )

                save = st.form_submit_button(
                    "Save update",
                    type="primary"
                )

            if save:

                if action(
                    lambda: db.update_request(
                        uid,
                        chosen["id"],
                        new_status,
                        priority,
                        route
                    ),
                    "Request updated."
                ):

                    st.rerun()

            history = db.status_history(
                uid,
                chosen["id"]
            )

            if history:

                st.dataframe(
                    history,
                    hide_index=True,
                    width="stretch"
                )

    # --- housing applications ---

    elif page == "Housing applications":

        st.markdown(
            "### Review housing applications"
        )

        records = db.housing_records(
            uid,
            staff=True
        )

        if not records:

            st.info(
                "No housing applications yet."
            )

        else:

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "student_name",
                            "residence_group",
                            "semester",
                            "room_type",
                            "status"
                        )
                    }
                    for x in records
                ],
                hide_index=True,
                width="stretch"
            )

            chosen = st.selectbox(
                "Select application",
                records,
                format_func=lambda x:
                    f"#{x['id']} · {x['student_name']}"
            )

            decision = st.selectbox(
                "Decision",
                [
                    "Submitted",
                    "Under review",
                    "Approved",
                    "Rejected"
                ],
                index=[
                    "Submitted",
                    "Under review",
                    "Approved",
                    "Rejected"
                ].index(
                    chosen["status"]
                )
            )

            if st.button(
                "Save housing decision",
                type="primary"
            ):

                if action(
                    lambda: db.housing_decision(
                        uid,
                        chosen["id"],
                        decision
                    ),
                    "Housing application updated."
                ):

                    st.rerun()

    # --- housing fees and payments (staff) ---

    elif page == "Housing fees & payments":
        payment_ui.render(uid,staff=True)

    elif page == "RA and Hall Council":

        st.markdown(
            "### Review leadership applications"
        )

        records = db.leadership_records(
            uid,
            staff=True
        )

        if not records:

            st.info(
                "No applications yet."
            )

        else:

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "student_name",
                            "program",
                            "academic_year",
                            "status"
                        )
                    }
                    for x in records
                ],
                hide_index=True,
                width="stretch"
            )

            chosen = st.selectbox(
                "Select application",
                records,
                format_func=lambda x:
                    f"#{x['id']} · {x['student_name']} · "
                    f"{x['program']}"
            )

            st.write(
                f"**Statement:** {chosen['statement']}"
            )

            st.write(
                f"**Experience:** "
                f"{chosen['experience'] or 'Not provided'}"
            )

            statuses = [
                "Submitted",
                "Under review",
                "Shortlisted",
                "Approved",
                "Rejected"
            ]

            decision = st.selectbox(
                "Decision",
                statuses,
                index=statuses.index(
                    chosen["status"]
                )
            )

            if st.button(
                "Save leadership decision",
                type="primary"
            ):

                if action(
                    lambda: db.leadership_decision(
                        uid,
                        chosen["id"],
                        decision
                    ),
                    "Application updated."
                ):

                    st.rerun()

    # --- roommate management ---

    elif page == "Roommate management":

        st.markdown(
            "### Roommate suggestions and manual assignments"
        )

        people = db.profiles(uid)

        pairs = db.all_suggestions(uid)

        if pairs:

            st.dataframe(
                pairs,
                hide_index=True,
                width="stretch"
            )

        else:

            st.info(
                "At least two compatible profiles are needed for suggestions."
            )

        st.markdown(
            "#### AI matching advisor"
        )

        st.caption(
            "OpenRouter recommends one eligible candidate and explains "
            "the preferences. Staff make the final decision."
        )

        consented = [
            person
            for person in people
            if person.get("ai_consent")
        ]

        if consented:

            target_ai = st.selectbox(
                "Student for AI review",
                consented,
                format_func=lambda p:
                    p["student_name"]
            )

            if st.button(
                "Generate AI recommendation",
                type="primary",
                disabled=not ai_service.available()
            ):

                try:

                    with st.spinner(
                        "Comparing anonymous preferences…"
                    ):

                        st.session_state[
                            f"ai_advice_{uid}"
                        ] = ai_service.recommend_roommate(
                            target_ai,
                            people
                        )

                except ai_service.AIError as error:

                    st.error(
                        str(error)
                    )

            advice = st.session_state.get(
                f"ai_advice_{uid}"
            )

            if advice and advice["first_id"] == target_ai["user_id"]:

                with st.container(border=True):

                    st.write(
                        f"**Suggested candidate: "
                        f"{advice['candidate_name']}** · "
                        f"Questionnaire score {advice['score']}%"
                    )

                    st.write(
                        advice["reason"]
                    )

                    st.caption(
                        advice["considerations"]
                    )

                    if st.button(
                        "Use this pair in assignment form"
                    ):

                        st.session_state[
                            f"pair_choice_{uid}"
                        ] = (
                            advice["first_id"],
                            advice["second_id"]
                        )

                        st.rerun()

        else:

            st.info(
                "AI advice becomes available when students opt in "
                "to AI processing."
            )

        if not ai_service.available():

            st.caption(
                "Connect your API key through the AI settings guide "
                "to enable this button."
            )

        if len(people) >= 2:

            st.markdown(
                "#### Review or manually assign a pair"
            )

            selected_pair = st.session_state.get(
                f"pair_choice_{uid}",
                (
                    people[0]["user_id"],
                    people[1]["user_id"]
                )
            )

            ids = [
                x["user_id"]
                for x in people
            ]

            with st.form(
                f"assignment_{selected_pair}"
            ):

                first = st.selectbox(
                    "Student 1",
                    people,
                    index=ids.index(
                        selected_pair[0]
                    )
                    if selected_pair[0] in ids
                    else 0,
                    format_func=lambda p:
                        p["student_name"]
                )

                second = st.selectbox(
                    "Student 2",
                    people,
                    index=ids.index(
                        selected_pair[1]
                    )
                    if selected_pair[1] in ids
                    else 1,
                    format_func=lambda p:
                        p["student_name"]
                )

                room = st.text_input(
                    "Room number",
                    placeholder="A-214"
                )

                assign_status = st.selectbox(
                    "Assignment status",
                    [
                        "Proposed",
                        "Confirmed",
                        "Needs review"
                    ]
                )

                release = st.selectbox(
                    "Release to students",
                    [
                        "Keep private for review",
                        "Publish now after confirmation",
                        "Schedule release after confirmation"
                    ]
                )

                release_day = st.date_input(
                    "Release date (Dubai time)",
                    value=datetime.now(
                        ZoneInfo("Asia/Dubai")
                    ).date()
                )

                release_clock = st.time_input(
                    "Release time (Dubai time)",
                    value=time(12, 0)
                )

                rationale = st.text_area(
                    "Staff review notes (staff only)"
                )

                save = st.form_submit_button(
                    "Save assignment / approval",
                    type="primary"
                )

            if save:

                when = (
                    None
                    if release == "Keep private for review"
                    else (
                        db.timestamp()
                        if release ==
                        "Publish now after confirmation"
                        else
                        datetime.combine(
                            release_day,
                            release_clock
                        ).isoformat(
                            timespec="seconds"
                        )
                    )
                )

                if action(
                    lambda: db.assign_roommates(
                        uid,
                        first["user_id"],
                        second["user_id"],
                        room,
                        assign_status,
                        when,
                        rationale
                    ),
                    "Assignment #{result} saved. "
                    "Confirmed matches appear when their release time is reached."
                ):

                    st.session_state.pop(
                        f"ai_advice_{uid}",
                        None
                    )

                    st.rerun()

        current = db.assignments(
            uid,
            staff=True
        )

        if current:

            st.markdown(
                "#### Current assignments"
            )

            st.dataframe(
                [
                    {
                        k: x[k]
                        for k in (
                            "id",
                            "first_name",
                            "second_name",
                            "room",
                            "status",
                            "score",
                            "publish_at"
                        )
                    }
                    for x in current
                ],
                hide_index=True,
                width="stretch"
            )

            revise = st.selectbox(
                "Assignment to review",
                current,
                format_func=lambda x:
                    f"#{x['id']} · {x['first_name']} + "
                    f"{x['second_name']}"
            )

            if st.button(
                "Load pair for review or reassignment"
            ):

                st.session_state[
                    f"pair_choice_{uid}"
                ] = (
                    revise["first_user_id"],
                    revise["second_user_id"]
                )

                st.rerun()

            remove = st.selectbox(
                "Assignment to remove",
                current,
                format_func=lambda x:
                    f"#{x['id']} · {x['first_name']} + "
                    f"{x['second_name']}"
            )

            if st.button(
                "Remove assignment"
            ):

                if action(
                    lambda: db.remove_assignment(
                        uid,
                        remove["id"]
                    ),
                    "Assignment removed."
                ):

                    st.rerun()

        if people:

            st.markdown(
                "#### Edit a preference record"
            )

            target = st.selectbox(
                "Student profile to edit",
                people,
                format_func=lambda p:
                    p["student_name"],
                key="profile_to_edit"
            )

            def choice(label, options, key):

                return st.selectbox(
                    label,
                    options,
                    index=options.index(
                        target[key]
                    ),
                    key=f"staff_{target['user_id']}_{key}"
                )

            with st.form(
                "edit_profile"
            ):

                a, b = st.columns(2)

                with a:

                    group = choice(
                        "Residence group",
                        [
                            "Female",
                            "Male"
                        ],
                        "residence_group"
                    )

                    room_type = choice(
                        "Room type",
                        list(db.ROOMMATE_ROOM_TYPES),
                        "room_type"
                    )

                    sleep = choice(
                        "Sleep",
                        [
                            "Early sleeper",
                            "Late sleeper",
                            "Flexible"
                        ],
                        "sleep"
                    )

                    wake = choice(
                        "Wake",
                        [
                            "Early riser",
                            "Late riser",
                            "Flexible"
                        ],
                        "wake"
                    )

                    study = choice(
                        "Study",
                        [
                            "Quiet room",
                            "Background noise is okay",
                            "I usually study outside"
                        ],
                        "study"
                    )

                with b:

                    clean = st.slider(
                        "Cleanliness",
                        1,
                        5,
                        int(
                            target["cleanliness"]
                        ),
                        key=f"staff_{target['user_id']}_cleanliness"
                    )

                    social = choice(
                        "Social",
                        [
                            "Rarely",
                            "Sometimes",
                            "Often"
                        ],
                        "social"
                    )

                    guests = choice(
                        "Guests",
                        [
                            "Never",
                            "Rarely",
                            "Sometimes",
                            "Often"
                        ],
                        "guests"
                    )

                    noise = choice(
                        "Noise",
                        [
                            "Quiet",
                            "Moderate",
                            "Lively"
                        ],
                        "noise"
                    )

                    smoking = choice(
                        "Smoking",
                        [
                            "No",
                            "Yes"
                        ],
                        "smoking"
                    )

                save_profile = st.form_submit_button(
                    "Save profile changes"
                )

            if save_profile:

                edited = dict(
                    target,
                    residence_group=group,
                    room_type=room_type,
                    sleep=sleep,
                    wake=wake,
                    study=study,
                    cleanliness=clean,
                    social=social,
                    guests=guests,
                    noise=noise,
                    smoking=smoking
                )

                if action(
                    lambda: db.staff_update_profile(
                        uid,
                        target["user_id"],
                        edited
                    ),
                    "Student profile updated."
                ):

                    st.rerun()

        st.caption(
            "Matching never assigns rooms automatically. "
            "Staff edits are logged."
        )

    # --- community matches ---

    elif page == "Community matches":

        st.markdown(
            "### Published community pairs"
        )

        board = db.community_matches(
            uid
        )

        if board:

            st.dataframe(
                board,
                hide_index=True,
                width="stretch"
            )

        else:

            st.info(
                "No released pairs with consent from both students yet."
            )

        st.caption(
            "The community board shows names only. Room numbers and "
            "questionnaire answers stay off the board."
        )

    # --- AI settings ---

    elif page == "AI settings":

        st.markdown(
            "### Connect the AI assistant"
        )

        st.success(
            "OpenRouter API key is configured."
            if ai_service.available()
            else
            "OpenRouter API key is not configured yet."
        )

        st.write(
            "Create .streamlit/secrets.toml in the app folder and add your OpenRouter key. "
            "Keep the existing OPENAI_API_KEY and OPENAI_MODEL setting names. "
            "Restart the app after saving."
        )

        st.code(
            'OPENAI_API_KEY = "your-openrouter-key-here"\n'
            'OPENAI_MODEL = "your-openrouter-model-id"',
            language="toml"
        )

        st.caption(
            "Keep the key on the server. Do not paste it into the "
            "chat or share the secrets file with your group."
        )

        st.write(
            "The connection uses OpenRouter with the existing OPENAI_API_KEY and OPENAI_MODEL settings. "
            "FAQ AI uses approved answers with source links. "
            "Matching AI uses anonymous lifestyle answers from "
            "students who opted in. AI advice never approves "
            "a room assignment."
        )

    # --- events management ---

    elif page == "Events management":

        st.markdown(
            "### Publish an event"
        )

        with st.form(
            "event",
            clear_on_submit=True
        ):

            title = st.text_input(
                "Event title"
            )

            day = st.date_input(
                "Date",
                value=date.today()
            )

            clock = st.time_input(
                "Start time",
                value=time(18, 0)
            )

            capacity = st.number_input(
                "Capacity",
                min_value=1,
                max_value=500,
                value=20
            )

            publish = st.form_submit_button(
                "Publish event",
                type="primary"
            )

        if publish:

            when = datetime.combine(
                day,
                clock
            ).strftime(
                "%Y-%m-%d %H:%M"
            )

            action(
                lambda: db.create_event(
                    uid,
                    title,
                    when,
                    int(capacity)
                ),
                "Event #{result} published."
            )

        st.dataframe(
            db.all_events(uid),
            hide_index=True,
            width="stretch"
        )

    # --- announcements ---

    elif page == "Announcements":

        st.markdown(
            "### Publish a residential notice"
        )

        for item in db.announcements():

            st.info(
                item["message"]
            )

        with st.form(
            "announcement",
            clear_on_submit=True
        ):

            message = st.text_area(
                "Announcement text"
            )

            publish = st.form_submit_button(
                "Publish notice",
                type="primary"
            )

        if publish:

            action(
                lambda: db.publish_announcement(
                    uid,
                    message
                ),
                "Announcement published."
            )

    # --- analytics ---

    elif page == "Analytics":

        st.markdown(
            "### Service request overview"
        )

        statuses, categories = db.request_analytics(
            uid
        )

        a, b = st.columns(2)

        with a:

            st.write(
                "Requests by status"
            )

            if statuses:

                st.bar_chart(
                    {
                        x["status"]: x["total"]
                        for x in statuses
                    }
                )

            else:

                st.info(
                    "No data yet."
                )

        with b:

            st.write(
                "Requests by category"
            )

            if categories:

                st.bar_chart(
                    {
                        x["category"]: x["total"]
                        for x in categories
                    }
                )

            else:

                st.info(
                    "No data yet."
                )

    # --- FAQ management ---

    elif page == "Visitor questions":
        public_portal.show_staff_inquiries(uid)

    elif page == "FAQ management":

        st.markdown(
            "### Approved FAQ entries"
        )

        st.dataframe(
            db.faqs(),
            hide_index=True,
            width="stretch"
        )

        with st.form(
            "faq",
            clear_on_submit=True
        ):

            category = st.text_input(
                "Category"
            )

            question = st.text_input(
                "Question"
            )

            answer = st.text_area(
                "Approved answer"
            )

            save = st.form_submit_button(
                "Add FAQ",
                type="primary"
            )

        if save:

            action(
                lambda: db.add_faq(
                    uid,
                    category,
                    question,
                    answer
                ),
                "FAQ #{result} saved."
            )

        entries = db.faqs()

        if entries:

            item = st.selectbox(
                "FAQ to edit",
                entries,
                format_func=lambda x:
                    x["question"]
            )

            with st.form(
                f"edit_faq_{item['id']}"
            ):

                category = st.text_input(
                    "Updated category",
                    value=item["category"]
                )

                question = st.text_input(
                    "Updated question",
                    value=item["question"]
                )

                answer = st.text_area(
                    "Updated approved answer",
                    value=item["answer"]
                )

                update = st.form_submit_button(
                    "Save FAQ changes",
                    type="primary"
                )

            if update:

                if action(
                    lambda: db.edit_faq(
                        uid,
                        item["id"],
                        category,
                        question,
                        answer
                    ),
                    "FAQ updated."
                ):

                    st.rerun()
