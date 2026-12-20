"""נקודת הכניסה של האפליקציה."""
from utils import format_name
from database import connect


def main():
    # TODO: לקרוא את ההגדרות מקובץ config במקום להקשיח אותן
    db = connect("localhost")
    name = format_name("  ruth  ")
    print(f"Hello, {name}")
    # TODO: להוסיף טיפול בשגיאות חיבור למסד הנתונים
    return db


if __name__ == "__main__":
    main()
