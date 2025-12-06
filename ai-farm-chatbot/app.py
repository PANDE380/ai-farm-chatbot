from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from models import SessionLocal, Knowledge
import re

# ============================================================
# CREATE APP
# ============================================================
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def home():
    return FileResponse("static/index.html")


# ============================================================
# MEMORY FOR AUTO LEARNING
# ============================================================
pending_learning = {}   # {ip: {question, crop, animal, intent}}


# ============================================================
# LANGUAGE TRANSLATIONS DICTIONARY
# ============================================================
translations = {
    "luganda": {
        "greeting": "Kale! Nnyinza ntya okukuyamba?",
        "hello": "Hello! How can I help you today?",
        "small_talk": "Ndi bulungi 😊 Nyinza ntya okukuyamba?",
        "thanks": "Webale nnyo",
        "stop": "Kale 👍 Nnyimirizza wano.",
        "learned": "Webale nnyo! Nnyize okukuyigira ✅",
        "unknown": "Ekibuuzo kino sikimanyi. Wandiika answere entuufu nnyige",
        "welcome": "Kale! Kaakase okukubaze",
    },
    "swahili": {
        "greeting": "Habari! Naweza kukusaidia vipi leo?",
        "hello": "Habari! Naweza kukusaidia vipi?",
        "small_talk": "Niko sawa 😊 Naweza kukusaidia nini?",
        "thanks": "Asante sana",
        "stop": "Sawa 👍 Nitaacha sasa.",
        "learned": "Asante! Nimejifunza hilo",
        "unknown": "Sijui swali hilo. Tafadhali andika jibu sahihi na nitajifunza.",
        "welcome": "Karibu! Tafadhali uliza maswali yoyote kuhusu kilimo",
    },
    "english": {
        "greeting": "Hello! How can I help you today?",
        "hello": "Hello! How can I help you today?",
        "small_talk": "I am fine 😊 What can I help you with?",
        "thanks": "You are welcome",
        "stop": "Okay 👍 I will stop now.",
        "learned": "Thank you! I have learned this",
        "unknown": "I do not know this yet. Please type the correct answer and I will learn it.",
        "welcome": "Welcome! Feel free to ask any farming questions",
    }
}


# ============================================================
# PREPROCESSING
# ============================================================
def preprocess(text: str) -> str:
    text = text.lower().strip()
    return re.sub(r"[^a-zA-Z0-9\s]", "", text)


# ============================================================
# IMPROVED LANGUAGE DETECTION
# ============================================================
def detect_language(text: str):
    """
    Detect language from user input.
    Returns: 'luganda', 'swahili', 'english', or other language codes
    """
    luganda_words = [
        "kale", "oli", "ojja", "webale", "jebale", "leka", "nkola", "njagala",
        "nkozi", "mukyala", "katonda", "bwino", "okutegeeza", "omusolo", "bulimi",
        "ekigere", "ekirala", "ekintu", "oluvannyuma", "empigili", "omuliro",
        "omusolo", "kumala", "okukola", "okwagala", "nnina", "ntya", "nnyinza", 
        "nnyize", "njagala"
    ]
    
    swahili_words = [
        "habari", "asante", "karibu", "sawa", "sana", "leo", "vipi", "hilo",
        "tafadhali", "andika", "jibu", "sahihi", "nijifunze", "uliza", "maswali",
        "kuhusu", "kilimo", "mimea", "matunda", "mbegu", "watering", "mavua",
        "ukame", "mvua", "ardhi", "mbolea", "wadudu", "magonjwa", "mkate",
        "kiswahili", "kumanya", "kuku", "ng'ombe", "mbuzi", "chakula", "kupanda",
        "kutana", "mahindi", "maharagwe", "nyanya", "muhogo", "kondoo"
    ]
    
    # Convert to lowercase for matching
    text_lower = text.lower()
    
    # Count language words
    luganda_count = sum(1 for word in luganda_words if word in text_lower)
    swahili_count = sum(1 for word in swahili_words if word in text_lower)
    
    # If significant content found, return language
    if luganda_count >= 2:
        return "luganda"
    elif luganda_count >= 1 and len(text_lower) < 20:
        return "luganda"
    
    if swahili_count >= 2:
        return "swahili"
    elif swahili_count >= 1 and len(text_lower) < 20:
        return "swahili"
    
    # Check for common patterns
    luganda_patterns = ["nnina", "ntya", "nnyinza", "nnyize", "okukola"]
    swahili_patterns = ["na", "ili", "kwa", "za"]
    
    if any(pattern in text_lower for pattern in luganda_patterns):
        return "luganda"
    
    return "english"


# ============================================================
#  HUMAN + FARMING INTENTS
# ============================================================
def rule_intent(text: str):

    #  HUMAN CHAT
    if any(w in text for w in ["hi", "hello", "hey", "kale", "reply me in"]):
        return "greeting"

    if any(w in text for w in ["how are you", "how are u", "oli otya"]):
        return "small_talk"

    if any(w in text for w in ["thank", "thanks", "webale", "jebale"]):
        return "thanks"

    if any(w in text for w in ["wrong", "not correct", "that is wrong", "si kituufu"]):
        return "wrong_answer"

    if any(w in text for w in ["stop", "enough", "leave me", "leka"]):
        return "stop"

    #  FARMING ONLY
    if any(w in text for w in ["plant", "seed", "grow", "simba"]):
        return "planting"

    if any(w in text for w in ["pest", "pests", "disease", "sick", "mulwadde"]):
        return "pest_disease"

    if any(w in text for w in ["fertilizer", "manure", "ebyobulimi"]):
        return "fertilizer"

    return "general"


# ============================================================
# ENTITY EXTRACTION
# ============================================================
def extract_entities(text: str):
    crops = ["maize", "beans", "tomato", "matooke", "cassava"]
    animals = ["chicken", "cow", "goat"]

    crop = next((c for c in crops if c in text), None)
    animal = next((a for a in animals if a in text), None)

    return {"crop": crop, "animal": animal}


# ============================================================
# MODELS
# ============================================================
class UserQuery(BaseModel):
    question: str


# ============================================================
#  MAIN CHAT + AUTO LEARNING (FIXED)
# ============================================================
@app.post("/ask")
async def ask_chatbot(query: UserQuery):
    db = SessionLocal()
    user_ip = "default_user"

    # Extract first question if multiple questions are asked
    # Split by ? and take the first one
    questions = query.question.split("?")
    first_question = questions[0].strip() + "?" if questions[0].strip() else query.question
    
    clean_q = preprocess(first_question)
    intent = rule_intent(clean_q)
    entities = extract_entities(clean_q)
    language = detect_language(clean_q)

    # ========================================================
    #  STEP 2: USER PROVIDES CORRECT ANSWER
    # ========================================================
    if user_ip in pending_learning:
        learn_data = pending_learning.pop(user_ip)

        new_knowledge = Knowledge(
            question=learn_data["question"],   #  store real question
            crop=learn_data["crop"],
            intent=learn_data["intent"],
            answer=query.question              #  store correct answer
        )

        db.add(new_knowledge)
        db.commit()

        lang = language if language in translations else "english"
        return {"answer": translations[lang]["learned"]}


    # ========================================================
    #  SMART DATABASE SEARCH - INTELLIGENT MATCHING
    # =======================================================
    
    # Translate Swahili/Luganda farming terms to English for matching
    term_mappings = {
        # Swahili to English
        "mahindi": "maize", "maharagwe": "beans", "nyanya": "tomato", "muhogo": "cassava",
        "mbolea": "fertilizer", "wadudu": "pests", "magonjwa": "disease", "mimea": "crops",
        "ardhi": "soil", "kumimina": "water", "mufumo": "system", "kupanda": "plant",
        "kutana": "harvest", "kuzaa": "breed", "ng'ombe": "cattle", "kuku": "chicken",
        "mbuzi": "goat", "kondoo": "sheep", "samaki": "fish", "kumanya": "maize",
        # Luganda to English
        "maize": "maize", "katale": "beans", "nakati": "tomato", "masannyalaze": "cassava",
        "emboozi": "fertilizer", "kwata": "pests", "bulimi": "farming", "lumbe": "crops"
    }
    
    # Try exact match first
    result = db.query(Knowledge).filter(
        Knowledge.question == clean_q
    ).first()
    
    # If no exact match, try intelligent keyword matching
    if not result:
        keywords = clean_q.split()
        
        # Translate keywords if they're in Swahili/Luganda
        translated_keywords = []
        for keyword in keywords:
            if keyword in term_mappings:
                translated_keywords.append(term_mappings[keyword])
            else:
                translated_keywords.append(keyword)
        
        # Filter out common words
        common_words = {"the", "a", "an", "and", "or", "is", "do", "how", "what", "my", "on", "in", "i", "for", "should", "with", "to", "from", "best", "can", "be", "ni", "ya", "wa", "kwa", "za", "ku", "na", "ile"}
        keywords = [k for k in translated_keywords if k not in common_words and len(k) > 2]
        
        if keywords:
            # Search for questions containing multiple keywords
            best_match = None
            best_score = 0
            
            all_questions = db.query(Knowledge).all()
            for q in all_questions:
                score = sum(1 for keyword in keywords if keyword in q.question)
                if score > best_score:
                    best_score = score
                    best_match = q
            
            if best_match and best_score > 0:
                result = best_match
    
    if result:
        return {"answer": result.answer}


    # ========================================================
    #  HUMAN CHAT RESPONSES (ONLY IF NO DATABASE MATCH)
    # ========================================================
    lang = language if language in translations else "english"
    
    if intent == "greeting":
        return {"answer": translations[lang]["greeting"]}

    if intent == "small_talk":
        return {"answer": translations[lang]["small_talk"]}

    if intent == "thanks":
        return {"answer": translations[lang]["thanks"]}

    if intent == "stop":
        return {"answer": translations[lang]["stop"]}


    # ========================================================
    #  STEP 1: ONLY FARMING & GENERAL QUESTIONS CAN BE LEARNED
    # ========================================================
    if intent in ["planting", "pest_disease", "fertilizer", "general"]:

        pending_learning[user_ip] = {
            "question": clean_q,
            "crop": entities["crop"],
            "animal": entities["animal"],
            "intent": intent
        }

        return {"answer": translations[lang]["unknown"]}


    # ========================================================
    #  DEFAULT SAFE RESPONSE
    # ========================================================
    return {"answer": "Please ask a farming-related question"} if language == "english" else {"answer": "Nsaba obuuze ekibuuzo kya bulimi"}


# ============================================================
# ADMIN ENDPOINTS FOR KNOWLEDGE MANAGEMENT
# ============================================================

@app.get("/api/admin/knowledge")
def get_all_knowledge():
    """Get all knowledge entries from database"""
    db = SessionLocal()
    all_knowledge = db.query(Knowledge).all()
    db.close()
    
    results = []
    for k in all_knowledge:
        results.append({
            "id": k.id,
            "question": k.question,
            "answer": k.answer,
            "intent": k.intent,
            "crop": k.crop,
            "language": k.language,
            "topic": k.topic
        })
    return {"data": results, "count": len(results)}


@app.post("/api/admin/knowledge")
def add_knowledge(question: str, answer: str, intent: str = "general", crop: str = None, topic: str = None):
    """Add new knowledge entry to database"""
    db = SessionLocal()
    
    # Check if question already exists
    existing = db.query(Knowledge).filter(
        Knowledge.question == question.lower().strip()
    ).first()
    
    if existing:
        db.close()
        return {"error": "Question already exists", "status": 400}
    
    new_knowledge = Knowledge(
        question=question.lower().strip(),
        answer=answer.strip(),
        intent=intent,
        crop=crop,
        language="english",
        topic=topic
    )
    
    db.add(new_knowledge)
    db.commit()
    db.close()
    
    return {"message": "Knowledge added successfully", "status": 201}


@app.put("/api/admin/knowledge/{knowledge_id}")
def update_knowledge(knowledge_id: int, question: str = None, answer: str = None, intent: str = None, crop: str = None, topic: str = None):
    """Update existing knowledge entry"""
    db = SessionLocal()
    
    knowledge = db.query(Knowledge).filter(Knowledge.id == knowledge_id).first()
    if not knowledge:
        db.close()
        return {"error": "Knowledge not found", "status": 404}
    
    if question:
        knowledge.question = question.lower().strip()
    if answer:
        knowledge.answer = answer.strip()
    if intent:
        knowledge.intent = intent
    if crop:
        knowledge.crop = crop
    if topic:
        knowledge.topic = topic
    
    db.commit()
    db.close()
    
    return {"message": "Knowledge updated successfully", "status": 200}


@app.delete("/api/admin/knowledge/{knowledge_id}")
def delete_knowledge(knowledge_id: int):
    """Delete knowledge entry"""
    db = SessionLocal()
    
    knowledge = db.query(Knowledge).filter(Knowledge.id == knowledge_id).first()
    if not knowledge:
        db.close()
        return {"error": "Knowledge not found", "status": 404}
    
    db.delete(knowledge)
    db.commit()
    db.close()
    
    return {"message": "Knowledge deleted successfully", "status": 200}


@app.get("/api/admin/stats")
def get_stats():
    """Get database statistics"""
    db = SessionLocal()
    
    total = db.query(Knowledge).count()
    by_intent = {}
    
    intents = db.query(Knowledge.intent).distinct().all()
    for (intent,) in intents:
        count = db.query(Knowledge).filter(Knowledge.intent == intent).count()
        by_intent[intent] = count
    
    db.close()
    
    return {
        "total_entries": total,
        "by_intent": by_intent,
        "status": 200
    }


@app.get("/admin")
def admin_page():
    """Serve admin dashboard"""
    return FileResponse("static/admin.html")
