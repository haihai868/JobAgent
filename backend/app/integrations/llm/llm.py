import os
from langchain.chat_models import init_chat_model
from langchain_google_genai import ChatGoogleGenerativeAI
from app.core.config import settings
from dotenv import load_dotenv
load_dotenv()

# model = init_chat_model(
#     model="gemini-3.8-flash",
#     temperature=0.1,
# )
model = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
    temperature=0.1,
)