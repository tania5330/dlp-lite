from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import settings

PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Redacta resúmenes ejecutivos DLP en español, sin PII."),
    ("user", "Periodo: {period}\nKPIs: {kpis}\nTop tipos: {top_types}\nMTTR: {mttr}"),
])


def build_report_chain():
    llm = ChatOpenAI(model=settings.openai_model, temperature=0.3, api_key=settings.openai_api_key)
    return PROMPT | llm | StrOutputParser()
