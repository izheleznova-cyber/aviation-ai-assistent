import sqlite3
from datetime import datetime

DB_NAME = 'reports_db.sqlite'

import sqlite3

def init_database():
    """Инициализирует базу данных (создаёт таблицы если нет)"""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    
    # Таблица студентов
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        user_id INTEGER PRIMARY KEY,
        full_name TEXT,
        group_name TEXT,
        registered_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Таблица отчётов
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS lab_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        full_name TEXT,
        group_name TEXT,
        topic TEXT,
        score REAL,
        status TEXT,
        page_count INTEGER,
        submitted_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    conn.commit()
    conn.close()

def register_student(user_id, full_name, group_name):
    """Регистрирует студента в БД"""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    cursor.execute("""
    INSERT OR REPLACE INTO students (user_id, full_name, group_name)
    VALUES (?, ?, ?)
    """, (user_id, full_name, group_name))
    conn.commit()
    conn.close()

def get_student_info(user_id):
    """Получает информацию о студенте"""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    cursor.execute("SELECT full_name, group_name FROM students WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return {'full_name': result[0], 'group_name': result[1]}
    return None

def save_report(user_id, full_name, group_name, topic, score, status, page_count):
    """Сохраняет отчёт в БД"""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO lab_reports (user_id, full_name, group_name, topic, score, status, page_count)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, full_name, group_name, topic, score, status, page_count))
    conn.commit()
    conn.close()
    

def init_db():
    """Создаёт таблицы для студентов и отчётов."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Таблица студентов (кэш регистраций)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            group_name TEXT,
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица отчётов (история проверок)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            student_name TEXT,
            group_name TEXT,
            lab_name TEXT,
            score INTEGER,
            status TEXT,
            pages_count INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES students(user_id)
        )
    """)
    
    conn.commit()
    conn.close()

def register_student(user_id: int, full_name: str, group_name: str):
    """Сохраняет данные студента."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO students (user_id, full_name, group_name)
        VALUES (?, ?, ?)
    """, (user_id, full_name, group_name))
    conn.commit()
    conn.close()

def get_student_info(user_id: int) -> dict:
    """Получает данные студента."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT full_name, group_name FROM students WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {"full_name": result[0], "group_name": result[1]}
    return None

def save_report(user_id: int, full_name: str, group_name: str, lab_name: str, 
                score: int, status: str, pages_count: int):
    """Сохраняет результат проверки отчёта."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO reports (user_id, student_name, group_name, lab_name, score, status, pages_count)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, full_name, group_name, lab_name, score, status, pages_count))
    conn.commit()
    conn.close()
def save_to_database(student_id, topic, work_text, grade, validation):
    """Сохранить работу и метаданные"""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO lab_reports 
    (student_id, topic, work_title, grade, topic_confidence, 
     title_match_score, submission_date, work_text)
    VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?)
    """, (
        student_id,
        topic,
        validation.get('declared_title', ''),
        grade,
        validation.get('confidence', 0),
        validation.get('title_match_score', 0),
        work_text
    ))
    
    conn.commit()
    conn.close()

# database.py

def save_report(user_id, full_name, group_name, topic, score, status, page_count, topic_confidence=None):
    """Сохраняет отчёт в базу данных."""
    conn = sqlite3.connect('reports_db.sqlite')
    cursor = conn.cursor()
    
    # Проверяем существует ли колонка topic_confidence
    try:
        cursor.execute("""
        INSERT INTO lab_reports 
        (user_id, full_name, group_name, topic, score, status, page_count, topic_confidence, submitted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """, (user_id, full_name, group_name, topic, score, status, page_count, topic_confidence))
    except sqlite3.OperationalError:
        # Если колонки нет — сохраняем без неё
        cursor.execute("""
        INSERT INTO lab_reports 
        (user_id, full_name, group_name, topic, score, status, page_count, submitted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """, (user_id, full_name, group_name, topic, score, status, page_count))
    
    conn.commit()
    conn.close()

# Инициализация при импорте
init_db()