import json
import os
from typing import Optional, List, Dict
from logger import logger

class KnowledgeBase:
    """Работа с базой знаний (двуязычная)"""
    
    def __init__(self, faq_file: str = 'faq.json'):
        self.faq_file = faq_file
        self.questions = self._load_faq()
    
    def _load_faq(self) -> List[Dict]:
        """Загрузка базы знаний из JSON"""
        try:
            if os.path.exists(self.faq_file):
                with open(self.faq_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                logger.warning(f"Файл {self.faq_file} не найден")
                return []
        except Exception as e:
            logger.error(f"Ошибка загрузки FAQ: {e}")
            return []
    
    def reload(self):
        """Перезагрузка базы знаний"""
        self.questions = self._load_faq()
        logger.info("База знаний перезапущена")
    
    def search(self, question: str, variants: List[str] = None) -> Optional[Dict]:
        """Поиск ответа в базе знаний"""
        if not self.questions:
            return None
        
        search_variants = [question.lower()] + [v.lower() for v in (variants or [])]
        
        best_match = None
        best_score = 0
        
        for faq_item in self.questions:
            faq_question = faq_item['question'].lower()
            
            if question.lower() == faq_question:
                return faq_item
            
            for variant in search_variants:
                score = self._calculate_similarity(variant, faq_question)
                if score > best_score and score > 0.6:
                    best_score = score
                    best_match = faq_item
        
        return best_match
    
    def search_bilingual(self, question: str, language: str = 'ru', variants: List[str] = None) -> Optional[Dict]:
        """Двуязычный поиск ответа"""
        if not self.questions:
            return None
        
        search_variants = [question.lower()] + [v.lower() for v in (variants or [])]
        
        best_match = None
        best_score = 0
        
        for faq_item in self.questions:
            faq_question = faq_item['question'].lower()
            faq_tags = [t.lower() for t in faq_item.get('tags', [])]
            
            if question.lower() == faq_question:
                return faq_item
            
            for variant in search_variants:
                score = self._calculate_similarity(variant, faq_question)
                tag_bonus = 0.1 if any(tag in variant for tag in faq_tags) else 0
                
                total_score = score + tag_bonus
                
                if total_score > best_score and total_score > 0.5:
                    best_score = total_score
                    best_match = faq_item
        
        return best_match
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Простая метрика схожести текстов"""
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union) if union else 0.0
    
    def get_by_tag(self, tag: str) -> List[Dict]:
        """Получить все вопросы по тегу"""
        return [q for q in self.questions if tag in q.get('tags', [])]
    
    def get_random_question(self) -> Optional[Dict]:
        """Случайный вопрос из базы"""
        import random
        return random.choice(self.questions) if self.questions else None