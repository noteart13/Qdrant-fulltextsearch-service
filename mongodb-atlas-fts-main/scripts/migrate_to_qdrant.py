import os
import logging
import uuid
from typing import List, Dict, Any, Generator
import bson
from pymongo import MongoClient
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, SparseVectorParams, PointStruct, SparseVector, SparseIndexParams
from fastembed import SparseTextEmbedding
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = "movies"
BATCH_SIZE = 50

class QdrantMigrator:
    def __init__(self, mongo_uri: str, qdrant_url: str):
        # self.mongo_client = MongoClient(mongo_uri) # Unused in BSON mode
        self.qdrant_client = QdrantClient(url=qdrant_url)
        # self.db = self.mongo_client["sample_mflix"]
        
        # Initialize Sparse Text Embedding model
        # Using Qdrant/bm25 which is designed for this exact use case
        logger.info("Loading SparseFastEmbed model (BM25)...")
        self.embedding_model = SparseTextEmbedding(model_name="Qdrant/bm25")
        logger.info("Model loaded.")

    def _get_mongo_docs(self, limit: int = 0) -> Generator[Dict[str, Any], None, None]:
        """Generator to fetch documents from BSON file."""
        bson_file = os.path.join(os.path.dirname(__file__), "..", "dump", "sample_mflix", "movies.bson")
        
        if not os.path.exists(bson_file):
            logger.error(f"BSON file not found at: {bson_file}")
            return

        with open(bson_file, 'rb') as f:
            iterator = bson.decode_file_iter(f)
            
            count = 0
            for doc in iterator:
                if limit > 0 and count >= limit:
                    break
                
                # Manual projection matching previous query
                # "title": 1, "fullplot": 1, "plot": 1, "year": 1, "cast": 1, "_id": 1
                filtered_doc = {
                    "title": doc.get("title"),
                    "fullplot": doc.get("fullplot"),
                    "plot": doc.get("plot"),
                    "year": doc.get("year"),
                    "cast": doc.get("cast"),
                    "poster": doc.get("poster"),
                    "imdb": doc.get("imdb"),
                    "runtime": doc.get("runtime"),
                    "mongo_id": str(doc.get("_id"))
                }
                
                yield filtered_doc
                count += 1

    def _create_collection(self):
        """Creates the Qdrant collection if it doesn't exist."""
        if not self.qdrant_client.collection_exists(COLLECTION_NAME):
            logger.info(f"Creating collection '{COLLECTION_NAME}'...")
            self.qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config={}, # No dense vectors for now
                sparse_vectors_config={
                    "text": SparseVectorParams(
                        index=SparseIndexParams(
                            on_disk=True,
                        )
                    )
                }
            )
            logger.info("Collection created.")
        else:
            logger.info(f"Collection '{COLLECTION_NAME}' already exists.")

    def migrate(self):
        """Main migration logic."""
        self._create_collection()
        
        batch_points: List[PointStruct] = []
        total_processed = 0

        logger.info("Starting migration...")
        
        docs_buffer = []
        
        # Generator for processing
        mongo_docs = self._get_mongo_docs(limit=0) # Set limit=0 for all docs
        
        for doc in mongo_docs:
            docs_buffer.append(doc)
            
            if len(docs_buffer) >= BATCH_SIZE:
                self._process_batch(docs_buffer)
                total_processed += len(docs_buffer)
                logger.info(f"Processed {total_processed} documents...")
                docs_buffer = []
        
        # Process remaining
        if docs_buffer:
            self._process_batch(docs_buffer)
            total_processed += len(docs_buffer)
            
        logger.info(f"Migration completed. Total documents: {total_processed}")

    def _process_batch(self, docs: List[Dict[str, Any]]):
        try:
             # Prepare text content
            texts = []
            for doc in docs:
                # Combine fields for search
                combined_text = f"{doc.get('title', '')} {doc.get('fullplot', '')} {doc.get('plot', '')}"
                texts.append(combined_text)
            
            # Generate embeddings in batch
            embeddings = list(self.embedding_model.embed(texts))
            
            points = []
            for doc, embedding in zip(docs, embeddings):
                # Validating embedding structure
                # SparseTextEmbedding returns object with .indices and .values
                
                point = PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_DNS, doc['mongo_id'])), # Deterministic UUID based on Mongo ID
                    vector={
                        "text": SparseVector(
                            indices=embedding.indices.tolist(),
                            values=embedding.values.tolist()
                        )
                    },
                    payload=doc
                )
                points.append(point)
            
            # Upload
            self.qdrant_client.upsert(
                collection_name=COLLECTION_NAME,
                points=points
            )
            
        except Exception as e:
            logger.error(f"Error processing batch: {e}")

if __name__ == "__main__":
    migrator = QdrantMigrator(MONGO_URI, QDRANT_URL)
    migrator.migrate()
