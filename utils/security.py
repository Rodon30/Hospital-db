# utils/security.py
# Утиліти безпеки та аудиту доступу

from database.connection import DatabaseManager


def log(db: DatabaseManager, user_id: int, action: str,
        table: str = None, record_id: int = None, details: str = None) -> None:
    """Записує подію безпеки до таблиці security_logs."""
    db.log_action(user_id, action, table, record_id, details)
