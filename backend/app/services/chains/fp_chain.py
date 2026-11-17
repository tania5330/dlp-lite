from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import settings


class FPSuggestion(BaseModel):
    pattern: str = Field(description="Regex segura para excluir")
    explanation: str = Field(description="Por qué es seguro")
    confidence: float = Field(ge=0.0, le=1.0)


PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Devuelve solo JSON válido con pattern, explanation, confidence."),
    ("user", "Tipo: {data_type}\nExtracto: {snippet}\nMotivo: {reason}"),
])


def build_fp_chain():
    llm = ChatOpenAI(model=settings.openai_model, temperature=0.0, api_key=settings.openai_api_key)
    return PROMPT | llm.with_structured_output(FPSuggestion)
