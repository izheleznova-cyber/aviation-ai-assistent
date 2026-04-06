import json
import re

# Читаем исходный файл
with open('input.txt', 'r', encoding='utf-8') as f:
    content = f.read()

# Определяем категории и их теги
CATEGORIES = {
    # Academic
    'расписание': ['расписание', 'неделя', 'сессия', 'практика', 'экзамены'],
    'дедлайны': ['дедлайн', 'сдача', 'работа', 'курсовая', 'отчёт', 'тест'],
    'экзамены': ['экзамен', 'сессия', 'пересдача', 'билет', 'допуск'],
    'оценки': ['оценка', 'успеваемость', 'балл', 'прогресс'],
    'доп_академические': ['курс', 'факультатив', 'стажировка', 'конференция', 'грант'],
    
    # Administrative
    'справки': ['справка', 'документ', 'диплом', 'подтверждение'],
    'заявления': ['заявление', 'отпуск', 'перевод', 'восстановление', 'апелляция'],
    'контакты': ['контакт', 'телефон', 'email', 'приём', 'обратная связь'],
    
    # Финансовые
    'финансы': ['оплата', 'квитанция', 'скидка', 'стипендия', 'возврат'],
    'организация': ['перевод', 'общежитие', 'страховка', 'виза'],
    
    # Навигация
    'навигация_физическая': ['корпус', 'кабинет', 'аудитория', 'где находится'],
    'навигация_к кому': ['к кому', 'кто отвечает', 'обратиться'],
    'навигация_цифровая': ['личный кабинет', 'platonus', 'приложение', 'пароль'],
    'авиационная_специфика': ['бпла', 'лётная', 'аэродром', 'симулятор', 'медкомиссия', 'ICAO'],
}

def get_tags(question: str, category_hint: str = None) -> list:
    """Генерируем теги на основе вопроса и категории"""
    tags = []
    q_lower = question.lower()
    
    # Добавляем тег категории если есть подсказка
    if category_hint:
        tags.append(category_hint)
    
    # Ищем ключевые слова
    for tag, keywords in CATEGORIES.items():
        if tag in tags:
            continue
        if any(kw in q_lower for kw in keywords):
            tags.append(tag)
            break  # Один основной тег
    
    # Если ничего не нашли — используем общий тег
    if not tags:
        tags.append('общий')
    
    return tags[:2]  # Максимум 2 тега

def parse_faq(content: str) -> list:
    """Парсим текст в список вопросов"""
    faq_list = []
    lines = content.split('\n')
    
    current_category = None
    category_tags = {
        'расписание': 'расписание',
        'дедлайн': 'дедлайны',
        'экзамен': 'экзамены',
        'оценка': 'оценки',
        'дополнительн': 'доп_академические',
        'справк': 'справки',
        'заявлен': 'заявления',
        'контакт': 'контакты',
        'финанс': 'финансы',
        'организацион': 'организация',
        'физическ': 'навигация_физическая',
        'к кому': 'навигация_к кому',
        'цифров': 'навигация_цифровая',
        'авиацион': 'авиационная_специфика',
        'дополнительн.*навиг': 'доп_навигация',
    }
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith('___') or line.startswith('№'):
            # Проверяем заголовки разделов
            for key, tag in category_tags.items():
                if re.search(key, line.lower()):
                    current_category = tag
                    break
            continue
        
        # Парсим строку: номер<tab>вопрос<tab>ответ
        match = re.match(r'^(\d+)\t(.+?)\t(.+)$', line)
        if match:
            num, question, answer = match.groups()
            
            # Очистка ответа от лишних символов
            answer = answer.strip().replace('🔔', 'колокольчик')
            
            # Генерируем теги
            tags = get_tags(question, current_category)
            
            faq_list.append({
                "question": question.strip(),
                "answer": answer,
                "tags": tags
            })
    
    return faq_list

# Парсим и сохраняем
faq_data = parse_faq(content)

with open('faq.json', 'w', encoding='utf-8') as f:
    json.dump(faq_data, f, ensure_ascii=False, indent=2)

print(f"✅ Готово! Создано {len(faq_data)} вопросов в faq.json")