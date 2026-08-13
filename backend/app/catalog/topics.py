from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass
class Topic:
    id: str
    mode: Literal["free_talk", "role_play", "description", "grammar"]
    title_ru: str
    title_en: str
    description_ru: str
    character: str
    target_grammar: str | None = None


TOPICS: list[Topic] = [
    # Free talk (Emma) — 6
    Topic("ft_family", "free_talk", "Моя семья", "My family", "Поговорите о вашей семье", "emma"),
    Topic("ft_job", "free_talk", "Моя работа", "My job", "Расскажите о вашей работе или учёбе", "emma"),
    Topic("ft_food", "free_talk", "Еда", "Food I like", "Любимая еда и рестораны", "emma"),
    Topic("ft_home", "free_talk", "Мой дом", "My home", "Описание вашего дома", "emma"),
    Topic("ft_hobbies", "free_talk", "Хобби", "My hobbies", "Ваши увлечения и интересы", "emma"),
    Topic("ft_weather", "free_talk", "Погода", "Weather & seasons", "Поговорите о погоде и временах года", "emma"),
    # Role-play (Tom) — 7
    Topic("rp_cafe", "role_play", "Кафе", "Café", "Закажите еду и напитки в кафе", "tom"),
    Topic("rp_airport", "role_play", "Аэропорт", "Airport", "Регистрация на рейс и посадка", "tom"),
    Topic("rp_hotel", "role_play", "Отель", "Hotel", "Заселение в отель и вопросы к рецепции", "tom"),
    Topic("rp_shop", "role_play", "Магазин", "Shop", "Покупка одежды и разговор с продавцом", "tom"),
    Topic("rp_doctor", "role_play", "У врача", "Doctor", "Приём у врача — опишите симптомы", "tom"),
    Topic("rp_directions", "role_play", "Дорога", "Directions", "Спросите как дойти до места", "tom"),
    Topic("rp_bank", "role_play", "Банк", "Bank", "Открытие счёта в банке", "tom"),
    # Description (Emma) — 5
    Topic("desc_day", "description", "Мой день", "My day", "Расскажите про ваш обычный день", "emma"),
    Topic("desc_room", "description", "Моя комната", "My room", "Опишите вашу комнату", "emma"),
    Topic("desc_weekend", "description", "Выходные", "Last weekend", "Что вы делали в выходные", "emma"),
    Topic("desc_friend", "description", "Лучший друг", "My best friend", "Расскажите о вашем друге", "emma"),
    Topic("desc_city", "description", "Мой город", "My city", "Опишите ваш город", "emma"),
    # Grammar (Grace) — 6
    Topic("gr_present", "grammar", "Present Simple", "Present Simple", "Тренировка Present Simple", "grace", "Present Simple"),
    Topic("gr_past", "grammar", "Past Simple", "Past Simple", "Тренировка Past Simple", "grace", "Past Simple"),
    Topic("gr_there_is", "grammar", "There is/are", "There is/are", "Тренировка конструкции there is/are", "grace", "there is/are"),
    Topic("gr_can", "grammar", "Can/can't", "Can/can't", "Тренировка can/can't", "grace", "can/can't"),
    Topic("gr_comparatives", "grammar", "Сравнения", "Comparatives", "Тренировка сравнительных прилагательных", "grace", "comparatives"),
    Topic("gr_going_to", "grammar", "Going to / will", "Going to / will", "Тренировка going to / will", "grace", "going to / will"),
]

TOPICS_BY_ID: dict[str, Topic] = {t.id: t for t in TOPICS}


def get_topic(topic_id: str) -> Topic | None:
    return TOPICS_BY_ID.get(topic_id)


def get_topics(mode: str | None = None) -> list[Topic]:
    if mode is None:
        return TOPICS
    return [t for t in TOPICS if t.mode == mode]
