from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres import PGVector

from app.core.config import settings

PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Responde usando solo el contexto. Si no hay evidencia, dilo."),
    ("user", "Contexto:\n{context}\n\nPregunta: {question}"),
])


def build_rag_chain(org_id: int):
    embeddings = OpenAIEmbeddings(api_key=settings.openai_api_key, model=settings.embeddings_model)
    store = PGVector(
        connection=settings.database_url,
        collection_name=f"findings_org_{org_id}",
        embeddings=embeddings,
        use_jsonb=True,
    )
    retriever = store.as_retriever(search_kwargs={"k": 6})
    llm = ChatOpenAI(model=settings.openai_model, temperature=0.1, api_key=settings.openai_api_key)
    return {"context": retriever, "question": lambda x: x["question"]} | PROMPT | llm | StrOutputParser()
