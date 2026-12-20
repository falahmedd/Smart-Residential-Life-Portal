"""Short how-to answers about the portal itself, so the chatbot can explain the website too."""

# these use negative ids so they can never clash with the ids of the real FAQs
# 'guide': True is how the app knows to label them as portal guide answers
GUIDE = [
    {
        "id": -1,
        "question": "What can I do on this portal?",
        "answer": (
            "Use the menu on the left. You can apply for housing, see the housing "
            "fees, record a (simulated) payment, report a maintenance problem, "
            "track your requests, apply for RA or Hall Council, fill in the "
            "roommate questionnaire, RSVP to events and ask questions in FAQ help. "
            "Announcements are shown on the Home page."
        ),
        "keywords": "portal website site menu pages features what can do home announcements",
    },
    {
        "id": -2,
        "question": "How do I reserve a seat for an event?",
        "answer": (
            "Open Events from the menu on the left. Every event shows its date and "
            "how many places are taken. Press RSVP to reserve your seat, or Cancel "
            "my RSVP if you change your mind. If an event is full the RSVP button "
            "is disabled."
        ),
        "keywords": "event events rsvp reserve seat book join register attend place spot cancel",
    },
    {
        "id": -3,
        "question": "How can I contact the Residential Life department?",
        "answer": (
            "You can email srld@aurak.ac.ae or call +971 7 246 8995. You can also "
            "ask the assistant here or browse the FAQ topics below the chat on the "
            "FAQ help page."
        ),
        "keywords": "contact email phone call number reach department office residential life srld help support",
    },
    {
        "id": -4,
        "question": "How do I apply for housing?",
        "answer": (
            "Open Housing registration. Fill in your Student ID, university email, "
            "residence group, semester and preferred room type (you can also add "
            "accessibility needs), tick the confirmation box and press Submit "
            "housing application. You can follow the status in My requests."
        ),
        "keywords": "apply application housing registration register room dorm accommodation semester",
    },
    {
        "id": -5,
        "question": "Where can I see the housing fees and pay?",
        "answer": (
            "Open Housing fees & payments. The tables show the housing fee, deposit, "
            "utilities and total for each room type, with Fall / Spring and Summer "
            "separated. After staff approve your application and create a charge, "
            "it appears under My housing charges, where you choose a payment method "
            "and press Record payment. Payments are simulated, so no real money is "
            "taken."
        ),
        "keywords": "fees fee price cost pay payment charge deposit utilities total money aed",
    },
    {
        "id": -6,
        "question": "How do I report a maintenance problem?",
        "answer": (
            "Open Maintenance request. Choose the building, enter your room number, "
            "pick the issue type (or Suggest a category), choose Normal or High "
            "urgency, describe the problem and press Submit maintenance request. "
            "Staff update the status and you can follow it in My requests."
        ),
        "keywords": "maintenance repair fix broken issue problem report plumbing electrical air conditioning internet furniture",
    },
    {
        "id": -7,
        "question": "How can I check the status of my requests and applications?",
        "answer": (
            "Open My requests. Your maintenance requests are listed there and you "
            "can filter them by status. Your housing and leadership applications "
            "are shown below them with their current status."
        ),
        "keywords": "status track tracking check request requests application progress update my requests",
    },
    {
        "id": -8,
        "question": "How do I apply to be an RA or join Hall Council?",
        "answer": (
            "Open RA and Hall Council, choose Resident Assistant or Hall Council, "
            "enter your Student ID and academic year, explain why you are "
            "interested, add any experience and press Submit application. Your "
            "applications and their status are listed on the same page."
        ),
        "keywords": "ra resident assistant hall council leadership apply application join role",
    },
    {
        "id": -9,
        "question": "How does the roommate matcher work?",
        "answer": (
            "Open Roommate matcher and answer the questionnaire step by step "
            "(lifestyle, goals and interests, and consents). Your answers are "
            "compared with other students in the same residence group and room "
            "type to give a compatibility score. Nationality is not used in the "
            "score. Staff review and approve every match, and your roommate shows "
            "up on the page after approval and the release time. Community matches "
            "only lists pairs where both students agreed to show their names."
        ),
        "keywords": "roommate roommates match matcher matching questionnaire compatibility score community pair hobbies interests",
    },
    {
        "id": -10,
        "question": "How do I use the FAQ help page and the chat assistant?",
        "answer": (
            "On FAQ help, press the Virtual assistant button in the bottom-right "
            "corner to chat. Under it you can browse the FAQ answers by topic and "
            "download the SRLD FAQ PDF."
        ),
        "keywords": "faq help chat chatbot assistant virtual questions topics pdf download",
    },
    {
        "id": -11,
        "question": "How do I sign out?",
        "answer": "Press the Sign out button at the top of the menu on the left.",
        "keywords": "sign out logout log out leave account switch",
    },
]

for item in GUIDE:
    item["category"] = "Portal guide"
    item["guide"] = True


# common words that would match almost every entry, so we skip them
STOP_WORDS = {
    "how", "can", "the", "what", "where", "when", "does", "and", "for", "you",
    "with", "are", "from", "this", "that", "have", "need", "want", "get",
    "please", "about", "do", "my", "your", "there", "any", "which", "who",
}


def search(query, limit=2):
    # same idea as the FAQ search: count how many of the words appear in the entry
    words = {
        word.lower().strip("?.,! ")
        for word in query.split()
        if len(word.strip("?.,! ")) > 2
    } - STOP_WORDS
    scored = []
    for item in GUIDE:
        text = (item["question"] + " " + item["keywords"]).lower()
        score = sum(word in text for word in words)
        if score:
            scored.append((score, item))
    # best score first, ties keep the order of the list
    scored.sort(key=lambda entry: -entry[0])
    return [item for _, item in scored[:limit]]
