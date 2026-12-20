"""All the SQLite database functions for the Residential Life portal."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path

DB_PATH = Path(__file__).with_name("residential_life.db")

CATEGORIES = (
    "Housing",
    "Maintenance",
    "RA application",
    "Hall Council interest",
    "General support",
)

STATUSES = (
    "Submitted",
    "Under review",
    "Needs information",
    "In progress",
    "Resolved",
    "Closed",
)

PRIORITIES = ("Normal", "High")

# roommates are only matched for shared rooms, using AURAK's room names
ROOMMATE_ROOM_TYPES = ("Large Sharing Room", "Small Sharing Room")

HOUSING_SEMESTERS = ("Fall 2026", "Spring 2027", "Summer 2027")

# buildings offered on the maintenance form (AURAK has six residential halls)
BUILDINGS = tuple(f"Residential Hall {n}" for n in range(1, 7))


def timestamp() -> str:
    return datetime.now(
        ZoneInfo("Asia/Dubai")
    ).replace(tzinfo=None).isoformat(timespec="seconds")


class _ClosingConnection(sqlite3.Connection):
    """Like a normal connection, but `with connect() as c:` also closes it.

    sqlite3's own context manager only commits or rolls back, which left
    connections open after every call.
    """

    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, timeout=10, factory=_ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def all_rows(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as connection:
        return [
            dict(row)
            for row in connection.execute(sql, params)
        ]


def initialize() -> None:
    with connect() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            role TEXT NOT NULL CHECK (role IN ('student', 'staff'))
        );

        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            category TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Submitted',
            priority TEXT NOT NULL DEFAULT 'Normal',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            event_date TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0)
        );

        CREATE TABLE IF NOT EXISTS rsvps (
            user_id INTEGER NOT NULL REFERENCES users(id),
            event_id INTEGER NOT NULL REFERENCES events(id),
            created_at TEXT NOT NULL,
            PRIMARY KEY (user_id, event_id)
        );

        CREATE TABLE IF NOT EXISTS faq (
            id INTEGER PRIMARY KEY,
            category TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY,
            request_id INTEGER NOT NULL REFERENCES requests(id),
            staff_id INTEGER NOT NULL REFERENCES users(id),
            old_status TEXT NOT NULL,
            new_status TEXT NOT NULL,
            changed_at TEXT NOT NULL
        );
        """)

        if connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO users(name,email,role) VALUES(?,?,?)",
                [
                    (
                        "Sample Student",
                        "student@example.test",
                        "student",
                    ),
                    (
                        "Second Student",
                        "student2@example.test",
                        "student",
                    ),
                    (
                        "Sample Staff",
                        "staff@example.test",
                        "staff",
                    ),
                ],
            )

        if connection.execute(
            "SELECT COUNT(*) FROM events"
        ).fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO events(title,event_date,capacity) VALUES(?,?,?)",
                [
                    (
                        "Residence welcome evening",
                        "2027-01-28 18:00",
                        20,
                    ),
                    (
                        "Study skills workshop",
                        "2027-02-04 17:00",
                        15,
                    ),
                ],
            )


def users() -> list[dict]:
    return all_rows(
        """
        SELECT id,name,email,role
        FROM users
        ORDER BY CASE role
            WHEN 'student' THEN 0
            ELSE 1
        END, name
        """
    )


def require_role(
    connection: sqlite3.Connection,
    user_id: int,
    role: str,
) -> None:
    row = connection.execute(
        "SELECT role FROM users WHERE id=?",
        (user_id,),
    ).fetchone()

    if not row or row["role"] != role:
        raise PermissionError(
            f"This action requires a {role} account."
        )


def submit_request(
    user_id: int,
    category: str,
    subject: str,
    description: str,
    priority: str = "Normal",
) -> int:

    subject = subject.strip()
    description = description.strip()

    if (
        category not in CATEGORIES
        or priority not in PRIORITIES
        or not subject
        or not description
    ):
        raise ValueError(
            "Choose a service and enter a subject and details."
        )

    if len(subject) > 100 or len(description) > 2000:
        raise ValueError(
            "Subject or details exceed the allowed length."
        )

    with connect() as connection:
        require_role(connection, user_id, "student")

        when = timestamp()

        cursor = connection.execute(
            """
            INSERT INTO requests(
                user_id,
                category,
                subject,
                description,
                priority,
                created_at,
                updated_at
            )
            VALUES(?,?,?,?,?,?,?)
            """,
            (
                user_id,
                category,
                subject,
                description,
                priority,
                when,
                when,
            ),
        )

        return cursor.lastrowid


def student_requests(user_id: int) -> list[dict]:
    with connect() as connection:
        require_role(connection, user_id, "student")

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    id,
                    category,
                    subject,
                    description,
                    status,
                    priority,
                    created_at,
                    updated_at
                FROM requests
                WHERE user_id=?
                ORDER BY id DESC
                """,
                (user_id,),
            )
        ]


def staff_requests(
    staff_id: int,
    category: str | None = None,
    status: str | None = None,
) -> list[dict]:

    with connect() as connection:
        require_role(connection, staff_id, "staff")

        query = """
            SELECT
                r.*,
                u.name AS student_name
            FROM requests r
            JOIN users u ON u.id=r.user_id
            WHERE 1=1
        """

        params: list = []

        if category:
            query += " AND r.category=?"
            params.append(category)

        if status:
            query += " AND r.status=?"
            params.append(status)

        return [
            dict(row)
            for row in connection.execute(
                query + " ORDER BY r.id DESC",
                params,
            )
        ]


def update_request(
    staff_id: int,
    request_id: int,
    status: str,
    priority: str,
    assigned_to: str | None = None,
) -> None:

    if status not in STATUSES or priority not in PRIORITIES:
        raise ValueError(
            "Select a valid status and priority."
        )

    with connect() as connection:
        require_role(connection, staff_id, "staff")

        current = connection.execute(
            """
            SELECT status,priority,assigned_to
            FROM requests
            WHERE id=?
            """,
            (request_id,),
        ).fetchone()

        if current is None:
            raise ValueError("Request not found.")

        if (
            current["status"] == status
            and current["priority"] == priority
            and (
                assigned_to is None
                or assigned_to == current["assigned_to"]
            )
        ):
            return

        when = timestamp()

        connection.execute(
            """
            UPDATE requests
            SET status=?,
                priority=?,
                assigned_to=?,
                updated_at=?
            WHERE id=?
            """,
            (
                status,
                priority,
                current["assigned_to"]
                if assigned_to is None
                else assigned_to,
                when,
                request_id,
            ),
        )

        if current["status"] != status:
            connection.execute(
                """
                INSERT INTO audit(
                    request_id,
                    staff_id,
                    old_status,
                    new_status,
                    changed_at
                )
                VALUES(?,?,?,?,?)
                """,
                (
                    request_id,
                    staff_id,
                    current["status"],
                    status,
                    when,
                ),
            )


def status_history(
    staff_id: int,
    request_id: int,
) -> list[dict]:

    with connect() as connection:
        require_role(connection, staff_id, "staff")

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    old_status,
                    new_status,
                    changed_at
                FROM audit
                WHERE request_id=?
                ORDER BY id
                """,
                (request_id,),
            )
        ]


def events_for_student(user_id: int) -> list[dict]:
    with connect() as connection:
        require_role(connection, user_id, "student")

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    e.id,
                    e.title,
                    e.event_date,
                    e.capacity,
                    COUNT(r.user_id) AS taken,
                    MAX(
                        CASE
                            WHEN r.user_id=? THEN 1
                            ELSE 0
                        END
                    ) AS joined
                FROM events e
                LEFT JOIN rsvps r
                    ON r.event_id=e.id
                GROUP BY e.id
                ORDER BY e.event_date,e.id
                """,
                (user_id,),
            )
        ]


def change_rsvp(
    user_id: int,
    event_id: int,
    join: bool,
) -> str:

    connection = connect()

    try:
        connection.execute("BEGIN IMMEDIATE")

        require_role(connection, user_id, "student")

        event = connection.execute(
            "SELECT capacity,event_date FROM events WHERE id=?",
            (event_id,),
        ).fetchone()

        if event is None:
            raise ValueError("Event not found.")

        joined = connection.execute(
            """
            SELECT 1
            FROM rsvps
            WHERE user_id=? AND event_id=?
            """,
            (user_id, event_id),
        ).fetchone()

        if join:
            if event["event_date"] <= timestamp()[:16].replace("T", " "):
                raise ValueError("This event has already taken place.")
            if joined:
                raise ValueError(
                    "You already RSVP'd for this event."
                )

            taken = connection.execute(
                "SELECT COUNT(*) FROM rsvps WHERE event_id=?",
                (event_id,),
            ).fetchone()[0]

            if taken >= event["capacity"]:
                raise ValueError("This event is full.")

            connection.execute(
                """
                INSERT INTO rsvps(
                    user_id,
                    event_id,
                    created_at
                )
                VALUES(?,?,?)
                """,
                (
                    user_id,
                    event_id,
                    timestamp(),
                ),
            )

            result = "RSVP confirmed."

        else:
            if not joined:
                raise ValueError(
                    "You have not RSVP'd for this event."
                )

            connection.execute(
                """
                DELETE FROM rsvps
                WHERE user_id=? AND event_id=?
                """,
                (user_id, event_id),
            )

            result = "RSVP cancelled."

        connection.commit()
        return result

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def create_event(
    staff_id: int,
    title: str,
    event_date: str,
    capacity: int,
) -> int:

    title = title.strip()

    if not title or len(title) > 120 or capacity < 1:
        raise ValueError(
            "Enter an event title and a positive capacity."
        )

    try:
        datetime.strptime(
            event_date,
            "%Y-%m-%d %H:%M",
        )
    except ValueError as error:
        raise ValueError(
            "Use YYYY-MM-DD HH:MM for the event date."
        ) from error
    if event_date <= timestamp()[:16].replace("T", " "):
        raise ValueError("The event date must be in the future.")

    with connect() as connection:
        require_role(connection, staff_id, "staff")

        return connection.execute(
            """
            INSERT INTO events(
                title,
                event_date,
                capacity
            )
            VALUES(?,?,?)
            """,
            (
                title,
                event_date,
                capacity,
            ),
        ).lastrowid


def all_events(staff_id: int) -> list[dict]:
    with connect() as connection:
        require_role(connection, staff_id, "staff")

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    e.id,
                    e.title,
                    e.event_date,
                    e.capacity,
                    COUNT(r.user_id) AS rsvps
                FROM events e
                LEFT JOIN rsvps r
                    ON r.event_id=e.id
                GROUP BY e.id
                ORDER BY e.event_date
                """
            )
        ]


def faqs() -> list[dict]:
    return all_rows(
        "SELECT * FROM faq ORDER BY category,id"
    )


def search_faq(query: str) -> list[dict]:
    words = {
        word.lower().strip("?.,! ")
        for word in query.split()
        if len(word.strip("?.,! ")) > 2
    }

    if not words:
        return []

    scored = []

    for item in faqs():
        text = (
            item["question"]
            + " "
            + item["category"]
        ).lower()

        score = sum(
            word in text
            for word in words
        )

        if score:
            scored.append((score, item))

    return [
        item
        for _, item in sorted(
            scored,
            key=lambda entry: (
                -entry[0],
                entry[1]["id"],
            ),
        )[:3]
    ]


def add_faq(
    staff_id: int,
    category: str,
    question: str,
    answer: str,
) -> int:

    values = (
        category.strip(),
        question.strip(),
        answer.strip(),
    )

    if not all(values):
        raise ValueError(
            "Category, question and answer are required."
        )

    with connect() as connection:
        require_role(connection, staff_id, "staff")

        return connection.execute(
            """
            INSERT INTO faq(
                category,
                question,
                answer
            )
            VALUES(?,?,?)
            """,
            values,
        ).lastrowid


# extra workflows we added after the first version (all sample data)

PROFILE_FIELDS = (
    "residence_group",
    "room_type",
    "sleep",
    "wake",
    "study",
    "cleanliness",
    "social",
    "guests",
    "noise",
    "smoking",
    "nationality",
    "languages",
    "hobbies",
    "interests",
    "passions",
    "major",
    "study_goals",
    "weekend",
    "temperature",
    "shared_space",
    "communication",
)

# how much each answer counts in the match score (nationality is left out on purpose)
WEIGHTS = {
    "sleep": 15, "wake": 10, "study": 13, "social": 8,
    "guests": 8, "noise": 10, "smoking": 10, "room_type": 5,
    "major": 3, "study_goals": 3, "weekend": 4,
    "temperature": 3, "shared_space": 3, "communication": 3,
    "languages": 3, "hobbies": 7, "interests": 6, "passions": 4,
}


def initialize_extended() -> None:
    with connect() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS housing_applications (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            student_number TEXT NOT NULL,
            university_email TEXT NOT NULL,
            residence_group TEXT NOT NULL,
            semester TEXT NOT NULL,
            room_type TEXT NOT NULL,
            accessibility_note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Submitted',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS leadership_applications (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            program TEXT NOT NULL,
            student_number TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            statement TEXT NOT NULL,
            experience TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Submitted',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS roommate_profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            residence_group TEXT NOT NULL,
            room_type TEXT NOT NULL,
            sleep TEXT NOT NULL,
            wake TEXT NOT NULL,
            study TEXT NOT NULL,
            cleanliness INTEGER NOT NULL
                CHECK(cleanliness BETWEEN 1 AND 5),
            social TEXT NOT NULL,
            guests TEXT NOT NULL,
            noise TEXT NOT NULL,
            smoking TEXT NOT NULL,
            consent_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS roommate_assignments (
            id INTEGER PRIMARY KEY,
            first_user_id INTEGER NOT NULL REFERENCES users(id),
            second_user_id INTEGER NOT NULL REFERENCES users(id),
            room TEXT NOT NULL,
            status TEXT NOT NULL,
            score INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK(first_user_id <> second_user_id)
        );

        CREATE TABLE IF NOT EXISTS profile_edits (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            staff_id INTEGER NOT NULL REFERENCES users(id),
            changed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            staff_id INTEGER NOT NULL REFERENCES users(id)
        );
        """)

        if "assigned_to" not in [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(requests)"
            )
        ]:
            connection.execute(
                """
                ALTER TABLE requests
                ADD COLUMN assigned_to TEXT
                NOT NULL DEFAULT 'Awaiting assignment'
                """
            )

        if not connection.execute(
            """
            SELECT 1
            FROM users
            WHERE email='mariam.demo@example.test'
            """
        ).fetchone():

            connection.execute(
                """
                INSERT INTO users(name,email,role)
                VALUES(?,?,?)
                """,
                (
                    "Mariam Demo",
                    "mariam.demo@example.test",
                    "student",
                ),
            )

        if not connection.execute(
            "SELECT 1 FROM announcements"
        ).fetchone():

            staff = connection.execute(
                """
                SELECT id
                FROM users
                WHERE role='staff'
                LIMIT 1
                """
            ).fetchone()[0]

            connection.execute(
                """
                INSERT INTO announcements(
                    message,
                    created_at,
                    staff_id
                )
                VALUES(?,?,?)
                """,
                (
                    "Welcome to the sample Residential Life portal.",
                    timestamp(),
                    staff,
                ),
            )

        # add sample preferences on the first run so there is a match to show
        if not connection.execute(
            "SELECT 1 FROM roommate_profiles"
        ).fetchone():

            for email, values in [
                (
                    "student2@example.test",
                    (
                        "Female",
                        "Large Sharing Room",
                        "Early sleeper",
                        "Early riser",
                        "Quiet room",
                        4,
                        "Sometimes",
                        "Rarely",
                        "Quiet",
                        "No",
                    ),
                ),
                (
                    "mariam.demo@example.test",
                    (
                        "Female",
                        "Large Sharing Room",
                        "Late sleeper",
                        "Late riser",
                        "Background noise is okay",
                        3,
                        "Often",
                        "Sometimes",
                        "Moderate",
                        "No",
                    ),
                ),
            ]:

                user = connection.execute(
                    """
                    SELECT id
                    FROM users
                    WHERE email=?
                    """,
                    (email,),
                ).fetchone()

                if user:
                    connection.execute(
                        """
                        INSERT INTO roommate_profiles(
                            user_id,
                            residence_group,
                            room_type,
                            sleep,
                            wake,
                            study,
                            cleanliness,
                            social,
                            guests,
                            noise,
                            smoking,
                            consent_at,
                            updated_at
                        )
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            user[0],
                            *values,
                            timestamp(),
                            timestamp(),
                        ),
                    )


def housing_apply(
    user_id: int,
    student_number: str,
    university_email: str,
    residence_group: str,
    semester: str,
    room_type: str,
    accessibility_note: str,
) -> int:

    if (
        not student_number.strip()
        or "@" not in university_email
        or not semester
    ):
        raise ValueError(
            "Enter a student ID and a valid university email."
        )

    if (
        residence_group not in ("Female", "Male")
        or semester not in HOUSING_SEMESTERS
        or room_type not in HOUSING_ROOM_TYPES + ("No preference",)
    ):
        raise ValueError(
            "Choose a valid residence group, semester and room type."
        )

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        # one active application per semester (a rejected one can be resubmitted)
        if connection.execute(
            """
            SELECT 1 FROM housing_applications
            WHERE user_id=? AND semester=? AND status<>'Rejected'
            """,
            (user_id, semester),
        ).fetchone():
            raise ValueError(
                "You already have a housing application for this semester. "
                "Check its status in My requests."
            )

        return connection.execute(
            """
            INSERT INTO housing_applications(
                user_id,
                student_number,
                university_email,
                residence_group,
                semester,
                room_type,
                accessibility_note,
                created_at
            )
            VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                user_id,
                student_number.strip(),
                university_email.strip(),
                residence_group,
                semester,
                room_type,
                accessibility_note.strip(),
                timestamp(),
            ),
        ).lastrowid


def housing_records(
    user_id: int,
    staff: bool = False,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "staff" if staff else "student",
        )

        query = """
            SELECT
                h.*,
                u.name AS student_name
            FROM housing_applications h
            JOIN users u
                ON u.id=h.user_id
        """

        params = () if staff else (user_id,)

        if not staff:
            query += " WHERE h.user_id=?"

        return [
            dict(x)
            for x in connection.execute(
                query + " ORDER BY h.id DESC",
                params,
            )
        ]


def housing_decision(
    staff_id: int,
    application_id: int,
    status: str,
) -> None:

    if status not in (
        "Submitted",
        "Under review",
        "Approved",
        "Rejected",
    ):
        raise ValueError(
            "Invalid housing status."
        )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        if not connection.execute(
            """
            SELECT 1
            FROM housing_applications
            WHERE id=?
            """,
            (application_id,),
        ).fetchone():

            raise ValueError(
                "Application not found."
            )

        connection.execute(
            """
            UPDATE housing_applications
            SET status=?
            WHERE id=?
            """,
            (
                status,
                application_id,
            ),
        )


def leadership_apply(
    user_id: int,
    program: str,
    student_number: str,
    academic_year: str,
    statement: str,
    experience: str,
) -> int:

    if (
        program not in (
            "Resident Assistant",
            "Hall Council",
        )
        or not student_number.strip()
        or not statement.strip()
    ):
        raise ValueError(
            "Enter your student ID and why you are interested."
        )

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        if connection.execute(
            """
            SELECT 1 FROM leadership_applications
            WHERE user_id=? AND program=? AND status<>'Rejected'
            """,
            (user_id, program),
        ).fetchone():
            raise ValueError(
                f"You already have an active {program} application."
            )

        return connection.execute(
            """
            INSERT INTO leadership_applications(
                user_id,
                program,
                student_number,
                academic_year,
                statement,
                experience,
                created_at
            )
            VALUES(?,?,?,?,?,?,?)
            """,
            (
                user_id,
                program,
                student_number.strip(),
                academic_year,
                statement.strip(),
                experience.strip(),
                timestamp(),
            ),
        ).lastrowid


def leadership_records(
    user_id: int,
    staff: bool = False,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "staff" if staff else "student",
        )

        query = """
            SELECT
                a.*,
                u.name AS student_name
            FROM leadership_applications a
            JOIN users u
                ON u.id=a.user_id
        """

        params = () if staff else (user_id,)

        if not staff:
            query += " WHERE a.user_id=?"

        rows = [
            dict(x)
            for x in connection.execute(
                query + " ORDER BY a.id DESC",
                params,
            )
        ]

        if not staff:
            for row in rows:
                row.pop("rationale", None)

        return rows


def leadership_decision(
    staff_id: int,
    application_id: int,
    status: str,
) -> None:

    if status not in (
        "Submitted",
        "Under review",
        "Shortlisted",
        "Approved",
        "Rejected",
    ):
        raise ValueError(
            "Invalid application status."
        )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        if not connection.execute(
            """
            SELECT 1
            FROM leadership_applications
            WHERE id=?
            """,
            (application_id,),
        ).fetchone():

            raise ValueError(
                "Application not found."
            )

        connection.execute(
            """
            UPDATE leadership_applications
            SET status=?
            WHERE id=?
            """,
            (
                status,
                application_id,
            ),
        )


def classify_maintenance(text: str) -> str:

    categories = {
        "Plumbing": (
            "water",
            "sink",
            "toilet",
            "leak",
            "shower",
        ),
        "Electrical": (
            "light",
            "electric",
            "socket",
            "power",
        ),
        "Air Conditioning": (
            "air condition",
            "cooling",
            "air conditioner",
            " ac ",
        ),
        "Internet": (
            "wifi",
            "internet",
            "network",
        ),
        "Furniture": (
            "bed",
            "chair",
            "desk",
            "wardrobe",
        ),
    }

    lower = " " + text.lower() + " "

    return next(
        (
            category
            for category, words in categories.items()
            if any(word in lower for word in words)
        ),
        "General Maintenance",
    )


def save_profile(
    user_id: int,
    profile: dict,
    consent: bool,
    public_consent: bool = False,
    ai_consent: bool = False,
) -> None:

    required_fields = (
        "residence_group", "room_type", "sleep", "wake", "study",
        "cleanliness", "social", "guests", "noise", "smoking",
    )
    if not consent or any(field not in profile for field in required_fields):
        raise ValueError(
            "Complete the questionnaire and consent to matching."
        )

    profile = dict(profile)
    optional_defaults = {
        "nationality": "",
        "languages": [],
        "hobbies": [],
        "interests": [],
        "passions": [],
        "major": "",
        "study_goals": "",
        "weekend": "",
        "temperature": "",
        "shared_space": "",
        "communication": "",
    }
    for field, default in optional_defaults.items():
        profile.setdefault(field, default)

    if profile["residence_group"] not in (
        "Female",
        "Male",
    ) or profile["room_type"] not in ROOMMATE_ROOM_TYPES:
        raise ValueError(
            "Select a valid residence group and room type."
        )

    if (
        not isinstance(profile["cleanliness"], int)
        or not 1 <= profile["cleanliness"] <= 5
    ):
        raise ValueError(
            "Cleanliness must be between 1 and 5."
        )

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        columns = ",".join(PROFILE_FIELDS)

        placeholders = ",".join(
            "?"
            for _ in PROFILE_FIELDS
        )

        updates = ",".join(
            f"{field}=excluded.{field}"
            for field in PROFILE_FIELDS
        )

        connection.execute(
            f"""
            INSERT INTO roommate_profiles(
                user_id,
                {columns},
                consent_at,
                updated_at
            )
            VALUES(
                ?,
                {placeholders},
                ?,
                ?
            )
            ON CONFLICT(user_id)
            DO UPDATE SET
                {updates},
                updated_at=excluded.updated_at
            """,
            (
                user_id,
                *(
                    json.dumps(profile[field], ensure_ascii=False)
                    if field in ("languages", "hobbies", "interests", "passions")
                    else profile[field]
                    for field in PROFILE_FIELDS
                ),
                timestamp(),
                timestamp(),
            ),
        )

        connection.execute(
            """
            UPDATE roommate_profiles
            SET public_consent=?,
                ai_consent=?
            WHERE user_id=?
            """,
            (
                int(public_consent),
                int(ai_consent),
                user_id,
            ),
        )

        connection.execute(
            """
            UPDATE roommate_assignments
            SET status='Needs review',
                publish_at=NULL
            WHERE first_user_id=?
               OR second_user_id=?
            """,
            (
                user_id,
                user_id,
            ),
        )


def _decode_profile(row) -> dict:
    item = dict(row)
    for field in ("languages", "hobbies", "interests", "passions"):
        value = item.get(field)
        if isinstance(value, str):
            try:
                value = json.loads(value or "[]")
            except json.JSONDecodeError:
                value = []
        item[field] = value if isinstance(value, list) else []
    return item


def profiles(staff_id: int) -> list[dict]:
    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        return [
            _decode_profile(x)
            for x in connection.execute(
                """
                SELECT
                    p.*,
                    u.name AS student_name
                FROM roommate_profiles p
                JOIN users u
                    ON u.id=p.user_id
                ORDER BY u.name
                """
            )
        ]


def my_profile(user_id: int) -> dict | None:
    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        row = connection.execute(
            """
            SELECT *
            FROM roommate_profiles
            WHERE user_id=?
            """,
            (user_id,),
        ).fetchone()

        return _decode_profile(row) if row else None


def match_score(first: dict, second: dict) -> int:
    """Compatibility score from 0 to 100 (lifestyle answers + shared interests). Nationality is not used."""
    first = _decode_profile(first)
    second = _decode_profile(second)
    # cleanliness is always worth 10 points, the other fields get added below
    total_weight = 10
    earned = 0.0
    for field, weight in WEIGHTS.items():
        a, b = first.get(field, ""), second.get(field, "")
        if field in ("languages", "hobbies", "interests", "passions"):
            a_set = {str(x).casefold() for x in (a or [])}
            b_set = {str(x).casefold() for x in (b or [])}
            # these are optional, so if both students skipped it we ignore the field
            # (otherwise two students with the same answers could never get 100%)
            if not (a_set or b_set):
                continue
            total_weight += weight
            # overlap = shared items divided by all items, so more in common = more points
            earned += weight * len(a_set & b_set) / len(a_set | b_set)
        else:
            if not a and not b:
                continue
            total_weight += weight
            # normal answers only get points when they are exactly the same
            if a and b and a == b:
                earned += weight
    # cleanliness is a 1-5 scale, so the closer the two numbers are the more points
    try:
        earned += max(0, 10 - abs(int(first.get("cleanliness", 3)) -
                                 int(second.get("cleanliness", 3))) * 2)
    except (TypeError, ValueError):
        pass
    return max(0, min(100, round(earned / total_weight * 100)))


def suggestions(user_id: int) -> list[dict]:
    # only students in the same residence group and room type can be matched,
    # then we sort them by score (highest first)
    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        own = connection.execute(
            """
            SELECT *
            FROM roommate_profiles
            WHERE user_id=?
            """,
            (user_id,),
        ).fetchone()

        if not own:
            return []
        own = _decode_profile(own)

        matches = []

        for row in connection.execute(
            """
            SELECT
                p.*,
                u.name AS student_name
            FROM roommate_profiles p
            JOIN users u
                ON u.id=p.user_id
            WHERE p.user_id<>?
              AND p.residence_group=?
              AND p.room_type=?
            """,
            (
                user_id,
                own["residence_group"],
                own["room_type"],
            ),
        ):

            match = _decode_profile(row)
            match["score"] = match_score(
                own,
                match,
            )
            matches.append(match)

        return sorted(
            matches,
            key=lambda item: (
                -item["score"],
                item["student_name"],
            ),
        )


def all_suggestions(staff_id: int) -> list[dict]:
    people = profiles(staff_id)
    result = []

    for i, first in enumerate(people):
        for second in people[i + 1:]:

            if (
                first["residence_group"]
                == second["residence_group"]
                and first["room_type"]
                == second["room_type"]
            ):

                result.append(
                    {
                        "Student 1": first["student_name"],
                        "Student 2": second["student_name"],
                        "Residence group": first[
                            "residence_group"
                        ],
                        "Score": match_score(first, second),
                        "Shared hobbies": ", ".join(sorted(
                            set(first.get("hobbies", [])) & set(second.get("hobbies", []))
                        )) or "—",
                        "Shared interests": ", ".join(sorted(
                            set(first.get("interests", [])) & set(second.get("interests", []))
                        )) or "—",
                        "Shared languages": ", ".join(sorted(
                            set(first.get("languages", [])) & set(second.get("languages", []))
                        )) or "—",
                    }
                )

    return sorted(
        result,
        key=lambda row: -row["Score"],
    )


def assignments(
    user_id: int,
    staff: bool = False,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "staff" if staff else "student",
        )

        query = """
            SELECT
                a.*,
                u1.name AS first_name,
                u2.name AS second_name
            FROM roommate_assignments a
            JOIN users u1
                ON u1.id=a.first_user_id
            JOIN users u2
                ON u2.id=a.second_user_id
        """

        params = (
            ()
            if staff
            else (
                user_id,
                user_id,
                timestamp(),
            )
        )

        if not staff:
            query += """
                WHERE (
                    a.first_user_id=?
                    OR a.second_user_id=?
                )
                AND a.status='Confirmed'
                AND a.publish_at IS NOT NULL
                AND a.publish_at<=?
            """

        rows = [
            dict(x)
            for x in connection.execute(
                query + " ORDER BY a.id DESC",
                params,
            )
        ]

        if not staff:
            for row in rows:
                row.pop("rationale", None)

        return rows


def assign_roommates(
    staff_id: int,
    first_id: int,
    second_id: int,
    room: str,
    status: str,
    publish_at: str | None = None,
    rationale: str = "",
) -> int:

    if (
        first_id == second_id
        or not room.strip()
        or status not in (
            "Proposed",
            "Confirmed",
            "Needs review",
        )
    ):
        raise ValueError(
            "Choose two different students, a room, and a valid status."
        )

    if publish_at is not None:
        try:
            datetime.fromisoformat(publish_at)
        except ValueError as error:
            raise ValueError(
                "Enter a valid release date."
            ) from error

        if status != "Confirmed":
            raise ValueError(
                "Only confirmed assignments can be published."
            )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        people = [
            connection.execute(
                """
                SELECT *
                FROM roommate_profiles
                WHERE user_id=?
                """,
                (x,),
            ).fetchone()
            for x in (first_id, second_id)
        ]

        if (
            not all(people)
            or people[0]["residence_group"]
            != people[1]["residence_group"]
            or people[0]["room_type"]
            != people[1]["room_type"]
        ):
            raise ValueError(
                "Students must have profiles in the same residence group and room type."
            )

        connection.execute(
            """
            DELETE FROM roommate_assignments
            WHERE first_user_id IN (?,?)
               OR second_user_id IN (?,?)
            """,
            (
                first_id,
                second_id,
                first_id,
                second_id,
            ),
        )

        return connection.execute(
            """
            INSERT INTO roommate_assignments(
                first_user_id,
                second_user_id,
                room,
                status,
                score,
                updated_at,
                publish_at,
                rationale
            )
            VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                first_id,
                second_id,
                room.strip(),
                status,
                match_score(
                    people[0],
                    people[1],
                ),
                timestamp(),
                publish_at,
                rationale[:2000],
            ),
        ).lastrowid


def remove_assignment(
    staff_id: int,
    assignment_id: int,
) -> None:

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        connection.execute(
            """
            DELETE FROM roommate_assignments
            WHERE id=?
            """,
            (assignment_id,),
        )


def announcements() -> list[dict]:
    return all_rows(
        """
        SELECT id,message,created_at
        FROM announcements
        ORDER BY id DESC
        """
    )


def publish_announcement(
    staff_id: int,
    message: str,
) -> int:

    if not message.strip():
        raise ValueError(
            "Enter an announcement."
        )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        return connection.execute(
            """
            INSERT INTO announcements(
                message,
                created_at,
                staff_id
            )
            VALUES(?,?,?)
            """,
            (
                message.strip(),
                timestamp(),
                staff_id,
            ),
        ).lastrowid


def dashboard_counts(
    user_id: int,
    staff: bool = False,
) -> dict:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "staff" if staff else "student",
        )

        if staff:
            queries = {
                "Requests":
                    "SELECT COUNT(*) FROM requests",
                "In progress":
                    """
                    SELECT COUNT(*)
                    FROM requests
                    WHERE status='In progress'
                    """,
                "Housing applications":
                    """
                    SELECT COUNT(*)
                    FROM housing_applications
                    """,
                "Leadership applications":
                    """
                    SELECT COUNT(*)
                    FROM leadership_applications
                    """,
            }

        else:
            queries = {
                "My requests":
                    """
                    SELECT COUNT(*)
                    FROM requests
                    WHERE user_id=?
                    """,
                "Open requests":
                    """
                    SELECT COUNT(*)
                    FROM requests
                    WHERE user_id=?
                    AND status NOT IN ('Resolved','Closed')
                    """,
                "Housing applications":
                    """
                    SELECT COUNT(*)
                    FROM housing_applications
                    WHERE user_id=?
                    """,
                "Event RSVPs":
                    """
                    SELECT COUNT(*)
                    FROM rsvps
                    WHERE user_id=?
                    """,
            }

        return {
            label: connection.execute(
                sql,
                () if staff else (user_id,),
            ).fetchone()[0]
            for label, sql in queries.items()
        }


def request_analytics(
    staff_id: int,
) -> tuple[list[dict], list[dict]]:

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        by_status = [
            dict(x)
            for x in connection.execute(
                """
                SELECT
                    status,
                    COUNT(*) AS total
                FROM requests
                GROUP BY status
                """
            )
        ]

        by_category = [
            dict(x)
            for x in connection.execute(
                """
                SELECT
                    category,
                    COUNT(*) AS total
                FROM requests
                GROUP BY category
                """
            )
        ]

        return by_status, by_category


def staff_update_profile(
    staff_id: int,
    student_id: int,
    profile: dict,
) -> None:

    required_fields = (
        "residence_group", "room_type", "sleep", "wake", "study",
        "cleanliness", "social", "guests", "noise", "smoking",
    )
    if any(field not in profile for field in required_fields):
        raise ValueError("Complete every preference field.")
    profile = dict(profile)
    for field, default in {
        "nationality": "", "languages": [], "hobbies": [],
        "interests": [], "passions": [], "major": "",
        "study_goals": "", "weekend": "", "temperature": "",
        "shared_space": "", "communication": "",
    }.items():
        profile.setdefault(field, default)

    if profile["residence_group"] not in (
        "Female",
        "Male",
    ) or profile["room_type"] not in ROOMMATE_ROOM_TYPES:
        raise ValueError(
            "Select a valid residence group and room type."
        )

    if (
        not isinstance(profile["cleanliness"], int)
        or not 1 <= profile["cleanliness"] <= 5
    ):
        raise ValueError(
            "Cleanliness must be between 1 and 5."
        )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        if not connection.execute(
            """
            SELECT 1
            FROM roommate_profiles
            WHERE user_id=?
            """,
            (student_id,),
        ).fetchone():

            raise ValueError(
                "Student profile not found."
            )

        setters = ",".join(
            f"{field}=?"
            for field in PROFILE_FIELDS
        )

        connection.execute(
            f"""
            UPDATE roommate_profiles
            SET {setters},
                updated_at=?
            WHERE user_id=?
            """,
            (
                *(
                    json.dumps(profile[field], ensure_ascii=False)
                    if field in ("languages", "hobbies", "interests", "passions")
                    else profile[field]
                    for field in PROFILE_FIELDS
                ),
                timestamp(),
                student_id,
            ),
        )

        connection.execute(
            """
            UPDATE roommate_assignments
            SET status='Needs review',
                publish_at=NULL
            WHERE first_user_id=?
               OR second_user_id=?
            """,
            (
                student_id,
                student_id,
            ),
        )

        connection.execute(
            """
            INSERT INTO profile_edits(
                user_id,
                staff_id,
                changed_at
            )
            VALUES(?,?,?)
            """,
            (
                student_id,
                staff_id,
                timestamp(),
            ),
        )


def initialize_upgrade():
    with connect() as connection:

        for table, field, definition in [
            (
                "faq",
                "source_page",
                "INTEGER",
            ),
            (
                "roommate_profiles",
                "public_consent",
                "INTEGER NOT NULL DEFAULT 0",
            ),
            (
                "roommate_profiles",
                "ai_consent",
                "INTEGER NOT NULL DEFAULT 0",
            ),
            (
                "roommate_assignments",
                "publish_at",
                "TEXT",
            ),
            (
                "roommate_assignments",
                "rationale",
                "TEXT NOT NULL DEFAULT ''",
            ),
            ("roommate_profiles", "nationality", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "languages", "TEXT NOT NULL DEFAULT '[]'"),
            ("roommate_profiles", "hobbies", "TEXT NOT NULL DEFAULT '[]'"),
            ("roommate_profiles", "interests", "TEXT NOT NULL DEFAULT '[]'"),
            ("roommate_profiles", "passions", "TEXT NOT NULL DEFAULT '[]'"),
            ("roommate_profiles", "major", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "study_goals", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "weekend", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "temperature", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "shared_space", "TEXT NOT NULL DEFAULT ''"),
            ("roommate_profiles", "communication", "TEXT NOT NULL DEFAULT ''"),
        ]:

            if field not in [
                r["name"]
                for r in connection.execute(
                    f"PRAGMA table_info({table})"
                )
            ]:

                connection.execute(
                    f"""
                    ALTER TABLE {table}
                    ADD COLUMN {field} {definition}
                    """
                )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS migrations(
                name TEXT PRIMARY KEY
            )
            """
        )

        # earlier versions used Double / Triple for roommate room types
        connection.execute(
            "UPDATE roommate_profiles SET room_type='Large Sharing Room' WHERE room_type='Double'"
        )
        connection.execute(
            "UPDATE roommate_profiles SET room_type='Small Sharing Room' WHERE room_type='Triple'"
        )

        if not connection.execute(
            """
            SELECT 1
            FROM migrations
            WHERE name='srld_faq_2026'
            """
        ).fetchone():

            # delete only the old placeholder FAQs and keep the ones staff added
            connection.execute(
                """
                DELETE FROM faq
                WHERE question IN (?,?,?)
                """,
                (
                    "How do I report a maintenance issue?",
                    "How can I ask about housing registration?",
                    "How do I RSVP for an event?",
                ),
            )

            data = json.loads(
                Path(__file__)
                .with_name("faq_data.json")
                .read_text(encoding="utf-8")
            )

            connection.executemany(
                """
                INSERT INTO faq(
                    category,
                    question,
                    answer,
                    source_page
                )
                VALUES(?,?,?,?)
                """,
                [
                    (
                        x["category"],
                        x["question"],
                        x["answer"],
                        x["source_page"],
                    )
                    for x in data
                ],
            )

            connection.execute(
                """
                INSERT INTO migrations(name)
                VALUES('srld_faq_2026')
                """
            )


def community_matches(user_id):
    with connect() as connection:

        if not connection.execute(
            """
            SELECT 1
            FROM users
            WHERE id=?
            """,
            (user_id,),
        ).fetchone():

            raise PermissionError(
                "Choose an account."
            )

        return [
            dict(r)
            for r in connection.execute(
                """
                SELECT
                    u1.name AS student_1,
                    u2.name AS student_2
                FROM roommate_assignments a
                JOIN users u1
                    ON u1.id=a.first_user_id
                JOIN users u2
                    ON u2.id=a.second_user_id
                JOIN roommate_profiles p1
                    ON p1.user_id=a.first_user_id
                JOIN roommate_profiles p2
                    ON p2.user_id=a.second_user_id
                WHERE a.status='Confirmed'
                  AND a.publish_at IS NOT NULL
                  AND a.publish_at<=?
                  AND p1.public_consent=1
                  AND p2.public_consent=1
                ORDER BY a.id DESC
                """,
                (timestamp(),),
            )
        ]


def edit_faq(
    staff_id,
    faq_id,
    category,
    question,
    answer,
):

    if not all(
        x.strip()
        for x in (
            category,
            question,
            answer,
        )
    ):
        raise ValueError(
            "Complete all FAQ fields."
        )

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        connection.execute(
            """
            UPDATE faq
            SET category=?,
                question=?,
                answer=?,
                source_page=NULL
            WHERE id=?
            """,
            (
                category.strip(),
                question.strip(),
                answer.strip(),
                faq_id,
            ),
        )


# --- housing pricing and payments ---

HOUSING_SEASONS = (
    "Fall",
    "Spring",
    "Summer",
)

HOUSING_ROOM_TYPES = (
    "Large Single Room",
    "Small Single Room",
    "Large Sharing Room",
    "Small Sharing Room",
)


def initialize_payments() -> None:
    """Create the housing price, charge and payment tables (payments are simulated)."""

    with connect() as connection:

        connection.executescript("""
        CREATE TABLE IF NOT EXISTS housing_rates (
            id INTEGER PRIMARY KEY,
            season TEXT NOT NULL
                CHECK (season IN ('Fall', 'Spring', 'Summer')),
            room_type TEXT NOT NULL,
            housing_fee REAL NOT NULL
                CHECK (housing_fee >= 0),
            security_deposit REAL NOT NULL
                CHECK (security_deposit >= 0),
            utilities_fee REAL NOT NULL
                CHECK (utilities_fee >= 0),
            UNIQUE(season, room_type)
        );

        CREATE TABLE IF NOT EXISTS housing_charges (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL
                REFERENCES users(id),
            housing_application_id INTEGER
                REFERENCES housing_applications(id),
            season TEXT NOT NULL,
            room_type TEXT NOT NULL,
            housing_fee REAL NOT NULL,
            security_deposit REAL NOT NULL,
            utilities_fee REAL NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL
                REFERENCES users(id),
            charge_id INTEGER NOT NULL
                REFERENCES housing_charges(id),
            amount REAL NOT NULL
                CHECK (amount > 0),
            payment_method TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Paid',
            transaction_ref TEXT NOT NULL UNIQUE,
            paid_at TEXT NOT NULL
        );
        """)

        # official AURAK housing prices from the project brief (in AED)
        if connection.execute(
            "SELECT COUNT(*) FROM housing_rates"
        ).fetchone()[0] == 0:

            rates = [
                (
                    "Fall",
                    "Large Single Room",
                    12100,
                    2000,
                    315,
                ),
                (
                    "Fall",
                    "Small Single Room",
                    11000,
                    2000,
                    315,
                ),
                (
                    "Fall",
                    "Large Sharing Room",
                    6600,
                    2000,
                    315,
                ),
                (
                    "Fall",
                    "Small Sharing Room",
                    5600,
                    2000,
                    315,
                ),

                (
                    "Spring",
                    "Large Single Room",
                    12100,
                    2000,
                    315,
                ),
                (
                    "Spring",
                    "Small Single Room",
                    11000,
                    2000,
                    315,
                ),
                (
                    "Spring",
                    "Large Sharing Room",
                    6600,
                    2000,
                    315,
                ),
                (
                    "Spring",
                    "Small Sharing Room",
                    5600,
                    2000,
                    315,
                ),

                (
                    "Summer",
                    "Large Single Room",
                    4235,
                    2000,
                    100,
                ),
                (
                    "Summer",
                    "Small Single Room",
                    3850,
                    2000,
                    100,
                ),
                (
                    "Summer",
                    "Large Sharing Room",
                    2310,
                    2000,
                    100,
                ),
                (
                    "Summer",
                    "Small Sharing Room",
                    1960,
                    2000,
                    100,
                ),
            ]

            connection.executemany(
                """
                INSERT INTO housing_rates(
                    season,
                    room_type,
                    housing_fee,
                    security_deposit,
                    utilities_fee
                )
                VALUES(?,?,?,?,?)
                """,
                rates,
            )


def housing_rates(
    season: str | None = None,
) -> list[dict]:

    if (
        season is not None
        and season not in HOUSING_SEASONS
    ):
        raise ValueError(
            "Invalid housing season."
        )

    query = """
        SELECT
            season,
            room_type,
            housing_fee,
            security_deposit,
            utilities_fee
        FROM housing_rates
    """

    params = ()

    if season:
        query += " WHERE season=?"
        params = (season,)

    query += """
        ORDER BY CASE room_type
            WHEN 'Large Single Room' THEN 1
            WHEN 'Small Single Room' THEN 2
            WHEN 'Large Sharing Room' THEN 3
            WHEN 'Small Sharing Room' THEN 4
            ELSE 5
        END
    """

    return all_rows(
        query,
        params,
    )


def create_housing_charge(
    staff_id: int,
    user_id: int,
    season: str,
    room_type: str,
    housing_application_id: int | None = None,
) -> int:

    if season not in HOUSING_SEASONS:
        raise ValueError(
            "Invalid housing season."
        )

    if room_type not in HOUSING_ROOM_TYPES:
        raise ValueError(
            "Invalid room type."
        )

    with connect() as connection:

        require_role(
            connection,
            staff_id,
            "staff",
        )

        student = connection.execute(
            """
            SELECT id
            FROM users
            WHERE id=?
              AND role='student'
            """,
            (user_id,),
        ).fetchone()

        if not student:
            raise ValueError(
                "Student account not found."
            )

        rate = connection.execute(
            """
            SELECT
                housing_fee,
                security_deposit,
                utilities_fee
            FROM housing_rates
            WHERE season=?
              AND room_type=?
            """,
            (
                season,
                room_type,
            ),
        ).fetchone()

        if not rate:
            raise ValueError(
                "Housing price not found."
            )

        total = (
            rate["housing_fee"]
            + rate["security_deposit"]
            + rate["utilities_fee"]
        )

        return connection.execute(
            """
            INSERT INTO housing_charges(
                user_id,
                housing_application_id,
                season,
                room_type,
                housing_fee,
                security_deposit,
                utilities_fee,
                total_amount,
                status,
                created_at
            )
            VALUES(?,?,?,?,?,?,?,?, 'Pending', ?)
            """,
            (
                user_id,
                housing_application_id,
                season,
                room_type,
                rate["housing_fee"],
                rate["security_deposit"],
                rate["utilities_fee"],
                total,
                timestamp(),
            ),
        ).lastrowid


def student_charges(
    user_id: int,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT *
                FROM housing_charges
                WHERE user_id=?
                ORDER BY id DESC
                """,
                (user_id,),
            )
        ]


def staff_charges(
    staff_id: int,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    c.*,
                    u.name AS student_name,
                    u.email AS student_email
                FROM housing_charges c
                JOIN users u
                    ON u.id=c.user_id
                ORDER BY c.id DESC
                """
            )
        ]


def make_payment(
    user_id: int,
    charge_id: int,
    payment_method: str,
) -> str:

    allowed_methods = (
        "Credit/Debit Card",
        "Bank Transfer",
        "Student Account",
    )

    if payment_method not in allowed_methods:
        raise ValueError(
            "Select a valid payment method."
        )

    with connect() as connection:

        require_role(
            connection,
            user_id,
            "student",
        )

        charge = connection.execute(
            """
            SELECT *
            FROM housing_charges
            WHERE id=?
              AND user_id=?
            """,
            (
                charge_id,
                user_id,
            ),
        ).fetchone()

        if not charge:
            raise ValueError(
                "Housing charge not found."
            )

        if charge["status"] == "Paid":
            raise ValueError(
                "This charge has already been paid."
            )

        transaction_ref = (
            "PAY-"
            + datetime.now(
                ZoneInfo("Asia/Dubai")
            ).strftime("%Y%m%d%H%M%S")
            + f"-{charge_id}"
        )

        paid_at = timestamp()

        connection.execute(
            """
            INSERT INTO payments(
                user_id,
                charge_id,
                amount,
                payment_method,
                status,
                transaction_ref,
                paid_at
            )
            VALUES(
                ?,
                ?,
                ?,
                ?,
                'Paid',
                ?,
                ?
            )
            """,
            (
                user_id,
                charge_id,
                charge["total_amount"],
                payment_method,
                transaction_ref,
                paid_at,
            ),
        )

        connection.execute(
            """
            UPDATE housing_charges
            SET status='Paid'
            WHERE id=?
            """,
            (charge_id,),
        )

        return transaction_ref


def student_payments(
    user_id: int,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            user_id,
            "student",
        )

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    p.*,
                    c.season,
                    c.room_type
                FROM payments p
                JOIN housing_charges c
                    ON c.id=p.charge_id
                WHERE p.user_id=?
                ORDER BY p.id DESC
                """,
                (user_id,),
            )
        ]


def staff_payments(
    staff_id: int,
) -> list[dict]:

    with connect() as connection:
        require_role(
            connection,
            staff_id,
            "staff",
        )

        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    p.*,
                    u.name AS student_name,
                    u.email AS student_email,
                    c.season,
                    c.room_type
                FROM payments p
                JOIN users u
                    ON u.id=p.user_id
                JOIN housing_charges c
                    ON c.id=p.charge_id
                ORDER BY p.id DESC
                """
            )
        ]