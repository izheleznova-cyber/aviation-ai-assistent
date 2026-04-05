import re
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


class LabWorkValidator:
    """Парсер детального отчёта по 16 критериям"""
    
    # Критерии с макс. баллами
    CRITERIA = {
        "1_Название": 5, "2_Цель": 5, "3_Схема": 5, "4_Оборудование": 5,
        "5_Теория": 5, "6_Таблица": 10, "7_Погрешность": 10, "8_Сравнение": 5,
        "9_Вклад_погрешностей": 5, "10_Вывод_по_цели": 10, "11_Улучшения": 5,
        "12_Авиация": 5, "13_График": 10, "14_Оси_графика": 5, "15_Аппроксимация": 5,
        "16_Английский": 5
    }
    
    def parse_qwen_response(self, response_text: str) -> Dict:
        """Парсит ответ Qwen в структурированный формат"""
        result = {
            "title": "Не определено",
            "overall_score": 0,
            "status": "UNKNOWN",
            "scores": {},
            "strong": [],
            "weak": [],
            "summary": "",
            "raw": response_text
        }
        
        try:
            # Базовые поля
            title = re.search(r'НАЗВАНИЕ:\s*(.+?)(?:\n|$)', response_text, re.I)
            if title:
                result["title"] = title.group(1).strip()
            
            score = re.search(r'ОБЩАЯ_ОЦЕНКА:\s*(\d+)', response_text, re.I)
            if score:
                result["overall_score"] = min(100, max(0, int(score.group(1))))
            
            status = re.search(r'СТАТУС:\s*(PASS|REVISION|FAIL)', response_text, re.I)
            if status:
                result["status"] = status.group(1)
            
            # Парсим детальные оценки по 16 критериям
            for crit_id, max_score in self.CRITERIA.items():
                pattern = rf'{re.escape(crit_id)}:\s*(\d+)(?:/\d+)?'
                match = re.search(pattern, response_text, re.I)
                if match:
                    val = int(match.group(1))
                    result["scores"][crit_id] = {"score": val, "max": max_score}
                else:
                    result["scores"][crit_id] = {"score": 0, "max": max_score}
            
            # Сильные/слабые стороны
            strong = re.search(r'СИЛЬНЫЕ:\s*(.+?)(?:\n\n|$)', response_text, re.I | re.DOTALL)
            if strong:
                result["strong"] = [s.strip() for s in strong.group(1).split('\n') if s.strip()][:3]
            
            weak = re.search(r'СЛАБЫЕ:\s*(.+?)(?:\n\n|$)', response_text, re.I | re.DOTALL)
            if weak:
                result["weak"] = [w.strip() for w in weak.group(1).split('\n') if w.strip()][:3]
            
            # Итог
            summary = re.search(r'ИТОГ:\s*(.+?)(?:\n|$)', response_text, re.I)
            if summary:
                result["summary"] = summary.group(1).strip()
                
        except Exception as e:
            logger.warning(f"⚠️ Ошибка парсинга: {str(e)[:100]}")
        
        return result