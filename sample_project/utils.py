"""פונקציות עזר קטנות."""


def format_name(name):
    # TODO: לתמוך גם בשמות עם מקף
    return name.strip().title()


def parse_int(value):
    # TODO: להחזיר ערך ברירת מחדל במקום לזרוק חריגה
    return int(value)


def is_empty(text):
    return not text or not text.strip()
