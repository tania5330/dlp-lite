from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import settings

PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Eres un analista SOC. Explica en español, breve y sin repetir datos sensibles."),
    ("user",
     "Tipo: {data_type}\nSeveridad: {severity}\nConfianza: {confidence}\n"
     "Ubicación: {path}\nExtracto ofuscado: {snippet}\n\n"
     "Explica el riesgo y recomienda remediación."),
])


def build_explain_chain():
    llm = ChatOpenAI(model=settings.openai_model, temperature=0.2, api_key=settings.openai_api_key)
    return PROMPT | llm | StrOutputParser()
