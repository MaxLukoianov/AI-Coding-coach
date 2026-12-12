# CIS 117 Final Project - AI Coding Practice Coach
# Maksim Lukoianov
# Saves completed quizzes and reads saved sessions using SQLite.
"""Store learning history in a local SQLite database."""

import json
import os
import sqlite3
from datetime import datetime

from quiz import validate_questions


class Database:
    """Create the database, save quiz attempts, and retrieve their history."""

    def __init__(self, filename: str = "") -> None:
        """Use a database in the project folder unless a path is supplied."""
        if filename:
            self.filename: str = filename
        else:
            self.filename = os.path.join(os.path.dirname(__file__), "coach.db")
        self.create_table()

    def create_table(self) -> None:
        """Create the table if this is the first time the app has run."""
        connection = sqlite3.connect(self.filename)
        try:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    lesson TEXT NOT NULL,
                    questions_json TEXT NOT NULL,
                    answers_json TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    total INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            connection.commit()
        finally:
            connection.close()

    def save_session(self, topic: str, difficulty: str, lesson: str,
                     questions: list, answers: list, score: int) -> int:
        """Save a completed Gemini quiz and return its database ID."""
        validate_questions(questions)
        if len(answers) != len(questions) or not 0 <= score <= len(questions):
            raise ValueError("Quiz answers or score are invalid.")

        connection = sqlite3.connect(self.filename)
        try:
            cursor = connection.execute("""
                INSERT INTO sessions
                    (topic, difficulty, lesson, questions_json, answers_json,
                     score, total, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                topic, difficulty, lesson,
                json.dumps(questions), json.dumps(answers),
                score, len(questions), "Gemini",
                datetime.now().astimezone().isoformat(timespec="seconds"),
            ))
            connection.commit()
            return cursor.lastrowid
        finally:
            connection.close()

    def list_sessions(self) -> list:
        """Return summaries of the most recent quiz attempts."""
        connection = sqlite3.connect(self.filename)
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute("""
                SELECT id, topic, difficulty, score, total, created_at
                FROM sessions ORDER BY id DESC LIMIT 100
            """).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def get_session(self, session_id: int) -> dict:
        """Retrieve a saved lesson and quiz for review."""
        connection = sqlite3.connect(self.filename)
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
        finally:
            connection.close()

        if row is None:
            return {}

        session: dict = dict(row)
        session["questions"] = json.loads(session["questions_json"])
        session["answers"] = json.loads(session["answers_json"])
        return session
