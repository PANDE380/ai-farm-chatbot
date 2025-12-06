import csv
from models import Knowledge, SessionLocal

db = SessionLocal()

with open("a sample_Farming_FAQ_Assistant_Dataset.csv", "r", newline="", encoding="utf-8") as csvfile:
    reader = csv.DictReader(csvfile)

    for row in reader:
        knowledge = Knowledge(
            question=row["Question"].lower().strip(),
            answer=row["Answer"].strip(),
            intent="general",
            crop=None,
            language="english",
            topic=None
        )

        db.add(knowledge)

    db.commit()

print("DATASET IMPORTED SUCCESSFULLY INTO SQLITE DATABASE")
