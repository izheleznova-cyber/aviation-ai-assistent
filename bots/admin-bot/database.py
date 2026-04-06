# database.py — Полностью исправленная версия
import os
import aiosqlite
import asyncio
import sqlite3
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from pathlib import Path
from logger import logger


class BotDatabase:
    """Асинхронная база данных для логирования диалогов"""

    def __init__(self, db_path: str = 'data/bot_logs.db'):
        self.db_path = db_path
        self._init_done = False

    async def init(self):
        """Инициализация БД (создание таблиц)"""
        # 🔑 КРИТИЧНО: создаём папку для БД, если её нет
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        if self._init_done:
            return

        async with aiosqlite.connect(self.db_path) as db:
            # Таблица пользователей (анонимизированная)
            await db.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    language_pref TEXT DEFAULT 'ru',
                    group_number TEXT,
                    is_active BOOLEAN DEFAULT TRUE
                )
            ''')

            # Таблица диалогов (основные логи)
            await db.execute('''
                CREATE TABLE IF NOT EXISTS dialogues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    input_type TEXT,
                    question TEXT,
                    question_normalized TEXT,
                    language TEXT,
                    category TEXT,
                    answer TEXT,
                    answer_source TEXT,
                    clarification_count INTEGER DEFAULT 0,
                    response_time_ms INTEGER,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')

            # Таблица для аналитики (агрегированные данные)
            await db.execute('''
                CREATE TABLE IF NOT EXISTS analytics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE,
                    metric_name TEXT,
                    metric_value REAL,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Индексы для ускорения поиска
            await db.execute('CREATE INDEX IF NOT EXISTS idx_dialogues_user ON dialogues(user_id)')
            await db.execute('CREATE INDEX IF NOT EXISTS idx_dialogues_time ON dialogues(timestamp)')
            await db.execute('CREATE INDEX IF NOT EXISTS idx_dialogues_category ON dialogues(category)')

            await db.commit()

        self._init_done = True
        logger.info(f"✅ База данных инициализирована: {self.db_path}")

    @asynccontextmanager
    async def get_connection(self):
        """Контекстный менеджер для подключения"""
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row  # Доступ по имени колонки
        try:
            yield conn
        finally:
            await conn.close()

    async def upsert_user(self, user_id: int, username: str = None,
                          language: str = 'ru', group_number: str = None):
        """Обновить или создать запись пользователя"""
        async with self.get_connection() as db:
            await db.execute('''
                INSERT INTO users (user_id, username, language_pref, group_number, last_seen)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = COALESCE(?, username),
                    language_pref = COALESCE(?, language_pref),
                    group_number = COALESCE(?, group_number),
                    last_seen = CURRENT_TIMESTAMP
            ''', (user_id, username, language, group_number,
                  username, language, group_number))
            await db.commit()

    async def log_dialogue(self, user_id: int, question: str, answer: str,
                           input_type: str = 'text', language: str = 'ru',
                           category: str = None, answer_source: str = 'qwen',
                           clarification_count: int = 0, response_time_ms: int = None,
                           question_normalized: str = None, metadata: Optional[Dict[str, Any]] = None):
        """Записать диалог в базу"""
        if metadata is not None:
            metadata = json.dumps(metadata, ensure_ascii=False)

        async with self.get_connection() as db:
            await db.execute('''
                INSERT INTO dialogues 
                (user_id, input_type, question, question_normalized, language, 
                 category, answer, answer_source, clarification_count, response_time_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, input_type, question, question_normalized, language,
                category, answer, answer_source, clarification_count, response_time_ms
            ))
            await db.commit()

            # Обновим last_seen у пользователя
            await self.upsert_user(user_id, language=language)

        logger.debug(f"📝 Лог записан: user={user_id}, cat={category}, src={answer_source}")

    async def get_user_history(self, user_id: int, limit: int = 50) -> List[Dict]:
        """Получить историю диалогов пользователя"""
        async with self.get_connection() as db:
            async with db.execute('''
                SELECT timestamp, input_type, question, answer, category, answer_source
                FROM dialogues 
                WHERE user_id = ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (user_id, limit)) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def get_analytics(self, start_date: str = None, end_date: str = None,
                            category: str = None) -> List[Dict]:
        """Получить аналитику за период"""
        async with self.get_connection() as db:
            query = '''
                SELECT 
                    COUNT(*) as total_questions,
                    COUNT(DISTINCT user_id) as unique_users,
                    answer_source,
                    category,
                    language,
                    AVG(response_time_ms) as avg_response_time
                FROM dialogues 
                WHERE 1=1
            '''
            params = []

            if start_date:
                query += ' AND timestamp >= ?'
                params.append(start_date)
            if end_date:
                query += ' AND timestamp <= ?'
                params.append(end_date)
            if category:
                query += ' AND category = ?'
                params.append(category)

            query += ' GROUP BY answer_source, category, language'

            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def export_to_csv(self, output_path: str, filters: Optional[Dict] = None) -> str:
        """Экспорт логов в CSV для анализа"""
        import pandas as pd

        async with self.get_connection() as db:
            query = '''
                SELECT d.timestamp, u.username, u.group_number, d.input_type,
                       d.question, d.answer, d.category, d.answer_source,
                       d.language, d.clarification_count, d.response_time_ms
                FROM dialogues d
                LEFT JOIN users u ON d.user_id = u.user_id
                WHERE 1=1
            '''
            params = []

            if filters:
                if filters.get('category'):
                    query += ' AND d.category = ?'
                    params.append(filters['category'])
                if filters.get('date_from'):
                    query += ' AND d.timestamp >= ?'
                    params.append(filters['date_from'])

            query += ' ORDER BY d.timestamp DESC'

            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                df = pd.DataFrame([dict(row) for row in rows])
                df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"📊 Экспорт в CSV: {output_path} ({len(df)} записей)")
        return output_path

    async def anonymize_user_data(self, user_id: int):
        """Анонимизация данных пользователя (по запросу / для соблюдения ПДн)"""
        async with self.get_connection() as db:
            await db.execute('''
                UPDATE users 
                SET username = 'ANONYMIZED', 
                    group_number = NULL,
                    is_active = FALSE
                WHERE user_id = ?
            ''', (user_id,))

            await db.execute('''
                UPDATE dialogues 
                SET question = '[ANONYMIZED]',
                    question_normalized = '[ANONYMIZED]'
                WHERE user_id = ?
            ''', (user_id,))

            await db.commit()

        logger.warning(f"🔒 Данные пользователя {user_id} анонимизированы")