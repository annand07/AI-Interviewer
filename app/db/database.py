

import os
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", "data/interview.db"))


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def init_db():
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Store interview session details
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS interview_sessions (
                session_id TEXT PRIMARY KEY,
                candidate_name TEXT NOT NULL,
                mode TEXT NOT NULL,
                difficulty INTEGER NOT NULL,
                total_questions INTEGER NOT NULL,
                status TEXT DEFAULT 'created',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Store uploaded resume information
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS interview_resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL UNIQUE,
                filename TEXT NOT NULL,
                resume_text TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (session_id)
                    REFERENCES interview_sessions(session_id)
                    ON DELETE CASCADE
            )
        """)

        # Store planned interview questions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS interview_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                question_number INTEGER NOT NULL,
                topic TEXT NOT NULL,
                question TEXT NOT NULL,
                difficulty INTEGER NOT NULL,

                FOREIGN KEY (session_id)
                    REFERENCES interview_sessions(session_id),

                UNIQUE(session_id, question_number)
            )
        """)

        # Store interview answers and evaluations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS interview_turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                turn_number INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                correctness INTEGER,
                relevance INTEGER,
                completeness INTEGER,
                clarity INTEGER,
                overall_score REAL,
                feedback TEXT,
                strengths TEXT,
                improvements TEXT,
                decision TEXT,
                next_question TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (session_id)
                    REFERENCES interview_sessions(session_id),

                UNIQUE(session_id, turn_number)
            )
        """)

        connection.commit()

        print("Database initialized successfully!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
