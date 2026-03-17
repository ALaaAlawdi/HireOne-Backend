from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
import chromadb
from langchain_core.documents import Document
from apps.core.logger import setup_logger
from typing import Optional, List
import os 
logger = setup_logger(__name__)


# ---------- Setup Models & Clients ----------


async def get_openai_embedding_model() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model="text-embedding-3-small")


async def get_persistent_client():
    return chromadb.PersistentClient(path="./chroma_db")


async def get_vector_store(collection_name: Optional[str]) -> Chroma:
    embedding_model = await get_openai_embedding_model()
    client = await get_persistent_client()
    return Chroma(
        client=client,
        collection_name=collection_name if collection_name else "base_center",
        embedding_function=embedding_model,
    )


async def get_text_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=250,
        separators=["\n\n", "\n", ".", " "],
    )


async def get_text_chunks(text: str) -> Optional[list[str]]:
    """Split into manageable chunks"""
    splitter = await get_text_splitter()
    return splitter.split_text(text)


# ---------- Data Ingestion ----------


async def read_txt(file_path: str) -> List[Document]:
    """Read TXT file, split into chunks, and return Documents with metadata"""
    documents = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        
        chunks = await get_text_chunks(text)
        for i, chunk in enumerate(chunks):
            documents.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "source": file_path,
                        "page": 1,
                        "chunk": i,
                    },
                )
            )
        return documents

    except Exception as e:
        logger.error(f"Error reading {file_path}: {e}")
        return []


# ---------- RAG Querying ----------


# async def run_rag_query(query: str):