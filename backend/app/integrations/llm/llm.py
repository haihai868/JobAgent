import os
from langchain.chat_models import init_chat_model
from langchain_google_genai import ChatGoogleGenerativeAI
from app.core.config import settings
from dotenv import load_dotenv
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
if api_key and not os.getenv("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = api_key

model = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
    temperature=0.1,
    google_api_key=api_key,
)