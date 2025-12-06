# models.py
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = "sqlite:///./database/farming.db"

Base = declarative_base()

class Knowledge(Base):
    __tablename__ = "knowledge"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(String, index=True)      # original english question text
    answer = Column(String)                    # english answer text
    intent = Column(String, index=True)        # e.g., planting, pest_disease, fertilizer
    crop = Column(String, index=True, nullable=True)   # e.g., maize, tomato, chicken
    language = Column(String, default="english")      # language of entry (english)
    topic = Column(String, nullable=True)      # optional broader topic

# Create the database engine
engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create tables (call this once)
Base.metadata.create_all(bind=engine)
