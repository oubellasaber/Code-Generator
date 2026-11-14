from models import CodeHistory

def find_existing(db, text, language):
    return db.query(CodeHistory).filter(
        CodeHistory.query == text,
        CodeHistory.language == language
    ).first()

def save_history(db, data):
    db.add(data)
    db.commit()
