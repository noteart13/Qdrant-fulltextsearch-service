import logging
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import SparseVector
from fastembed import SparseTextEmbedding
from app.config import Config
from app.utils.highlight_utils import highlight_text

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SearchService:
    def __init__(self):
        self.client = QdrantClient(url=Config.QDRANT_URL)
        self.collection_name = Config.QDRANT_COLLECTION
        # Initialize embedding model (Must match migration script)
        self.embedding_model = SparseTextEmbedding(model_name="Qdrant/bm25")

    def _get_sparse_vector(self, text: str) -> SparseVector:
        """Generates sparse vector for the query text."""
        embeddings = list(self.embedding_model.embed([text]))
        if not embeddings:
            return SparseVector(indices=[], values=[])
        
        embedding = embeddings[0]
        return SparseVector(
            indices=embedding.indices.tolist(),
            values=embedding.values.tolist()
        )

    def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Performs a standard full-text search using sparse vectors.
        Includes manual highlighting of results.
        """
        if not query:
            return []

        try:
            query_vector = self._get_sparse_vector(query)
            
            search_result = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                using="text",
                limit=limit
            ).points
            
            results = []
            for point in search_result:
                payload = point.payload
                
                # Apply Highlighting logic to mimic Atlas
                payload['highlights'] = [
                    {
                        "path": "title",
                        "texts": [
                            {"type": "hit", "value": highlight_text(payload.get('title', ''), query, tag="mark")}
                        ]
                    },
                     {
                        "path": "fullplot",
                        "texts": [
                             {"type": "hit", "value": highlight_text(payload.get('fullplot', ''), query, tag="mark")}
                        ]
                    }
                ]
                
                # For basic display, clean up original fields too if needed
                # But typically FTS demos show the highlighted snippet separately or replace it.
                # The visualizer usually looks at 'highlights' array.
                payload['score'] = point.score
                results.append(payload)
                
            return results
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def autocomplete(self, query: str) -> List[Dict[str, Any]]:
        """
        Simulates autocomplete using search. 
        Qdrant doesn't have partial token matching (EdgeNgram) via SparseVectors natively yet without custom tokenizers.
        We will use standard search for now which works fine for whole-word complication.
        """
        # Reuse search logic for now, but maybe strictly limit fields
        return self.search(query, limit=5)

    def search_compound(self, 
                       query_all: Optional[str] = None,
                       query_title: Optional[str] = None,
                       query_plot: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Handles compound search criteria.
        Realistically, BM25 is "bag of words", so we can concatenate queries 
        or use Qdrant Filter (if we had specific field vectors).
        
        For this migration, we will concatenate the specific field queries into a boosted main query.
        """
        combined_query_parts = []
        if query_all:
            combined_query_parts.append(query_all)
        if query_title:
             # artifically boost or just append
             combined_query_parts.append(query_title)
        if query_plot:
            combined_query_parts.append(query_plot)
            
        full_query = " ".join(combined_query_parts)
        return self.search(full_query)
