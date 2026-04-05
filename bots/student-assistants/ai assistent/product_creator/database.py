import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List, Dict

DB_NAME = "bot_statistics_v2.db"

def init_db():
    """Создаёт таблицы для статистики и пользователей."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_request DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица запросов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            prompt_tokens INTEGER,
            completion_tokens INTEGER,
            total_tokens INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)
    
    conn.commit()
    conn.close()

def add_user(user_id: int, username: str, first_name: str):
    """Добавляет или обновляет пользователя."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO users (user_id, username, first_name, last_request)
        VALUES (?, ?, ?, ?)
    """, (user_id, username, first_name, datetime.now()))  # ← datetime.now() ВАЖНО!
    conn.commit()
    conn.close()

def add_request_stats(user_id: int, prompt_tokens: int, completion_tokens: int, total_tokens: int):
    """Записывает статистику по запросу."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO requests (user_id, prompt_tokens, completion_tokens, total_tokens)
        VALUES (?, ?, ?, ?)
    """, (user_id, prompt_tokens, completion_tokens, total_tokens))
    
    # Обновляем время последнего запроса
    cursor.execute("""
        UPDATE users SET last_request = ? WHERE user_id = ?
    """, (datetime.now(), user_id))
    
    conn.commit()
    conn.close()

def get_user_stats(user_id: int) -> Dict:
    """Возвращает статистику пользователя."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Всего запросов
    cursor.execute("SELECT COUNT(*) FROM requests WHERE user_id = ?", (user_id,))
    total_requests = cursor.fetchone()[0]
    
    # Всего токенов
    cursor.execute("SELECT COALESCE(SUM(total_tokens), 0) FROM requests WHERE user_id = ?", (user_id,))
    total_tokens = cursor.fetchone()[0]
    
    # Запросы сегодня
    today = datetime.now().date()
    cursor.execute("""
        SELECT COUNT(*) FROM requests 
        WHERE user_id = ? AND DATE(created_at) = ?
    """, (user_id, today))
    today_requests = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "total_requests": total_requests,
        "total_tokens": total_tokens,
        "today_requests": today_requests
    }

def get_all_stats() -> List[Dict]:
    """Возвращает статистику всех пользователей (для админа)."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT u.user_id, u.username, u.first_name, 
               COUNT(r.id) as total_requests,
               COALESCE(SUM(r.total_tokens), 0) as total_tokens,
               MAX(r.created_at) as last_request
        FROM users u
        LEFT JOIN requests r ON u.user_id = r.user_id
        GROUP BY u.user_id
        ORDER BY total_requests DESC
    """)
    
    results = []
    for row in cursor.fetchall():
        results.append({
            "user_id": row[0],
            "username": row[1],
            "first_name": row[2],
            "total_requests": row[3],
            "total_tokens": row[4],
            "last_request": row[5]
        })
    
    conn.close()
    return results

def check_rate_limit(user_id: int, max_per_day: int = 20) -> tuple[bool, str]:
    """Проверяет лимит запросов в день."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    today = datetime.now().date()
    cursor.execute("""
        SELECT COUNT(*) FROM requests 
        WHERE user_id = ? AND DATE(created_at) = ?
    """, (user_id, today))
    
    count = cursor.fetchone()[0]
    conn.close()
    
    if count >= max_per_day:
        return False, f"😕 Лимит исчерпан! Ты сделал {count} запросов сегодня. Лимит: {max_per_day} в день."
    return True, ""

def check_spam_limit(user_id: int, min_seconds: int = 10) -> tuple[bool, str]:  # ← 10 секунд вместо 3
    """Проверяет, не слишком ли часто пользователь пишет."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("SELECT last_request FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    if not result or not result[0]:
        return True, ""
    
    try:
        last_request = datetime.fromisoformat(result[0])
        delta = (datetime.now() - last_request).total_seconds()
        
        if delta < min_seconds:
            return False, f"⏳ Подожди {int(min_seconds - delta)} сек. перед следующим запросом."
    except:
        return True, ""
    
    return True, ""

def check_token_limit(user_id: int, max_tokens_per_day: int = 10000) -> tuple[bool, str]:
    """Проверяет лимит токенов в день."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    today = datetime.now().date()
    cursor.execute("""
        SELECT COALESCE(SUM(total_tokens), 0) FROM requests
        WHERE user_id = ? AND DATE(created_at) = ?
    """, (user_id, today))
    
    used_tokens = cursor.fetchone()[0]
    conn.close()
    
    if used_tokens >= max_tokens_per_day:
        return False, f"😕 Лимит токенов исчерпан! Ты использовал {used_tokens:,} из {max_tokens_per_day:,} токенов сегодня."
    return True, ""

def check_token_limit(user_id: int, max_tokens_per_day: int = 10000) -> tuple[bool, str]:
    """Проверяет лимит токенов в день."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    today = datetime.now().date()
    cursor.execute("""
        SELECT COALESCE(SUM(total_tokens), 0) FROM requests
        WHERE user_id = ? AND DATE(created_at) = ?
    """, (user_id, today))
    
    used_tokens = cursor.fetchone()[0]
    conn.close()
    
    if used_tokens >= max_tokens_per_day:
        return False, f"😕 Лимит токенов исчерпан! Ты использовал {used_tokens:,} из {max_tokens_per_day:,} токенов сегодня."
    return True, ""

def get_daily_spending(user_id: int, days: int = 7) -> List[Dict]:
    """Возвращает расход токенов и примерную стоимость по дням."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    results = []
    for i in range(days):
        date = (datetime.now() - timedelta(days=i)).date()
        
        cursor.execute("""
            SELECT COUNT(*), COALESCE(SUM(total_tokens), 0) 
            FROM requests 
            WHERE user_id = ? AND DATE(created_at) = ?
        """, (user_id, date))
        
        count, tokens = cursor.fetchone()
        
        # 💰 Цены OpenAI (обнови при изменении тарифов)
        # gpt-4o-mini: $0.15 / 1M входных, $0.60 / 1M выходных
        # gpt-4o: $2.50 / 1M входных, $10 / 1M выходных
        # whisper-1: $0.006 / минута
        
        # Упрощённо: считаем все токены как gpt-4o-mini выходные
        estimated_cost = (tokens / 1_000_000) * 0.60
        
        results.append({
            "date": date.isoformat(),
            "requests": count,
            "tokens": tokens,
            "estimated_cost": round(estimated_cost, 4)
        })
    
    conn.close()
    return results

# Инициализация БД при импорте
init_db()