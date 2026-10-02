import os
from langchain.chat_models import init_chat_model
from app.core.config import settings
from dotenv import load_dotenv
load_dotenv()

model = init_chat_model(
    model_name="gemini-3.8-flash",
    temperature=0.1,
)