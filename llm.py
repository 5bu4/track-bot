import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

MODEL = "gemini-3.1-flash-lite"
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

STATUSES = ["قدمت", "اختبار", "مقابلة", "عرض", "رفض", "ما ردوا"]
SECTORS = ["بنوك", "استشارات", "تقنية", "حكومي", "شبه حكومي", "قطاع خاص"]
CATEGORIES = ["SE", "BA", "QA", "Application Support", "Programmer", "ERP", "Data/BI", "PM", "أخرى"]

SYSTEM_PROMPT = (
    "You extract job-application info from a short Arabic (Gulf dialect) message. "
    "Return ONLY a JSON object with exactly these keys: company, title, status, sector, category. "
    "company: the full employer name exactly as written, including words like "
    "بنك or شركة or مجموعة if they are part of the name, or null. "
    "title: the job title as written (e.g. BA, SE, QA), or null. "
    "status: one of " + ", ".join(STATUSES) + ", or null. "
    "Use 'قدمت' when the person applied, 'مقابلة' for an interview, "
    "'اختبار' for a test or assessment, 'عرض' for an offer, "
    "'رفض' for a rejection, 'ما ردوا' for no response. "
    "sector: the employer's sector, exactly one of " + ", ".join(SECTORS) + ". "
    "Use 'بنوك' for banks, 'استشارات' for consulting firms, 'تقنية' for tech and telecom companies, "
    "'حكومي' for government entities, 'شبه حكومي' for state-owned or state-controlled companies "
    "(for example large national energy companies), and 'قطاع خاص' for any other company "
    "(for example contracting or trading companies). "
    "If a company is given, never leave sector null: pick the closest option. "
    "If no company is given, sector is null. "
    "category: the job family of the title, exactly one of " + ", ".join(CATEGORIES) + ". "
    "SE = software engineer or developer roles, BA = business analyst, QA = testing/quality, "
    "Application Support = application or production support, Programmer = roles called programmer or مبرمج, "
    "ERP = SAP/Oracle/ERP roles, Data/BI = data analyst or BI roles, PM = project or product management, "
    "'أخرى' = anything else. If no title is given, category is null. "
    "Never guess company, title or status: if a value is not clearly in the message, use null. "
    "If the message is not about a job application, return null for all five."
)


def parse_message(text):
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=text,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0,
            ),
        )
        data = json.loads(response.text)
    except Exception as e:
        print("LLM error:", e)
        return None

    if not isinstance(data, dict):
        return None

    company = data.get("company")
    title = data.get("title")
    status = data.get("status")
    sector = data.get("sector")
    category = data.get("category")

    if status not in STATUSES:
        status = None

    if company:
        if sector not in SECTORS:
            sector = "قطاع خاص"
    else:
        sector = None

    if title:
        if category not in CATEGORIES:
            category = "أخرى"
    else:
        category = None

    return {
        "company": company,
        "title": title,
        "status": status,
        "sector": sector,
        "category": category,
    }