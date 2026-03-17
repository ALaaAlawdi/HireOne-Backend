from ..knowledge_center.setup import get_vector_store, read_txt
from apps.core.logger import setup_logger
from langchain_chroma import Chroma
from typing import Optional
from uuid import uuid4

logger = setup_logger(__name__)


class KnowledgeCenter:
    def __init__(self, collection_name):
        self.collection_name = collection_name if collection_name else None

    async def add_document(self, document_path: str) -> Optional[tuple]:
        try:
            documents = []
            vector_store: Chroma = await get_vector_store(
                collection_name=self.collection_name
            )
            
            documents = await read_txt(document_path)
            
            if not documents:
                return (
                    False,
                    "An Error Occured while reading the document, Please Try Again",
                )
            uuids = [str(uuid4()) for _ in range(len(documents))]
            await vector_store.aadd_documents(documents, ids=uuids)

            return (
                True,
                f"Successfully uploaded {len(documents)} chunks to {self.collection_name}",
            )
        except Exception as e:
            logger.error(f"There was an error while uploading the document ==> {e}")
            return False, str(e)

    async def get_answer(
        self, query: str, similarity_ratio: int  , file_path: Optional[str]
    ):
        try:
            vector_store: Chroma = await get_vector_store(self.collection_name)
            results = []
            if file_path:
                filter_dict = (
                    {"source": {"$in": [file_path]}} if self.collection_name else None
                )

                logger.info("Found Collection Name: " + str(self.collection_name))
                results = await vector_store.asimilarity_search(
                    query=query, k=similarity_ratio, filter=filter_dict
                )
            else:
                logger.info("No collection Found using Global Search")
                results = await vector_store.asimilarity_search(
                    query=query, k=similarity_ratio
                )
            docs_dict = [
                {"text": doc.page_content, "metadata": doc.metadata} for doc in results
            ]
            logger.info("Query run completed sending results")
            return docs_dict
        except Exception as e:
            logger.error("There is an error while querying from vector store ==> ", e)
            return None