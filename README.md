# Smart Residential Life Services Portal

A web portal for AURAK residential life services, built with Python, Streamlit and SQLite.
It has a student portal (10 pages), a staff workspace (13 pages) and a public visitor area.
Housing, maintenance, RA and Hall Council applications, roommate matching, events and FAQs are all in one place.
Payments are simulated, so no real money moves.

## 1. What you need

- Python 3.10 or newer
- An internet connection (to install the packages once, and for the AI features)

## 2. Install and run

**Windows (easiest):** double-click `start_windows.bat`. It creates a `.venv` folder, installs the packages and starts the portal.

**Any system:**

```
pip install -r requirements.txt
streamlit run app.py
```

Then open http://localhost:8501 in your browser.
The database `residential_life.db` is created automatically with sample data if it is missing.

## 3. Demo accounts

| Role | Email | Password |
|---|---|---|
| Student | student@example.test | StudentDemo9! |
| Staff | staff@example.test | StaffDemo9! |

Visitors need no account: choose **Visitor** on the first screen.
New students can also register themselves. Staff accounts cannot be self-registered.

## 4. AI features (OpenRouter)

The FAQ assistant and the roommate recommendation use an AI model through OpenRouter.
The settings are read from `.streamlit/secrets.toml`:

```
OPENAI_API_KEY = "your OpenRouter key"
OPENAI_MODEL = "the model id you want to use"
```

(The names start with OPENAI_ for historical reasons, but the provider is OpenRouter.)

- If `.streamlit/secrets.toml` is already in the folder, the AI is ready and the sidebar shows **AI connected**.
- If it is missing, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in the key and model.
- Staff can check the setup on the **AI settings** page.
- Without a key, or if OpenRouter is down or out of credits, the portal still works: the FAQ search uses keywords and roommates are ranked by the normal compatibility score.
- Never share the real key publicly. `secrets.toml` is listed in `.gitignore`.

The AI only sees the approved FAQs and the portal guide, or anonymous lifestyle answers from students who agreed to AI processing. Staff always make the final decision.

## 5. Run the tests

From this folder:

```
python -m unittest discover tests
python tests/check_pages.py
```

The first command runs the 25 unit tests. The second opens every student and staff page and checks the visitor question flow.
Both use a temporary database, so your real data is not touched.

## 6. Folder overview

| File or folder | What it does |
|---|---|
| `app.py` | Start file: sign-in, sidebar menu, all student and staff pages |
| `public_portal.py` | Sign-in screen and visitor pages |
| `payment_ui.py` | Fees and payments page |
| `db.py` | Database, business rules and roommate scoring |
| `access.py` | Passwords, sign-in, lockout and visitor questions |
| `ai_service.py` | Connection to OpenRouter and the checks on AI answers |
| `site_guide.py` | Help answers about the portal itself |
| `faq_data.json`, `SRLD_FAQs_and_Answers.pdf` | The 50 approved SRLD FAQs |
| `assets/` | Residence photos and logo |
| `tests/` | Unit tests and the end-to-end page check |
