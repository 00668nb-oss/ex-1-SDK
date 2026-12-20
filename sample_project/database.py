"""חיבור למסד נתונים (דמה)."""


def connect(host):
    # TODO: להחליף את החיבור המדומה בחיבור אמיתי
    return {"host": host, "connected": True}


def query(db, sql):
    # TODO: להגן מפני SQL injection
    return []


def close(db):
    db["connected"] = False
