"""
Base Subject RAG
===============

Abstract base class for all UPSC subject RAG systems.
Provides common interface and shared functionality.
"""

import asyncio
import hashlib
import json
import logging
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from agno.knowledge.document import Document
from agno.knowledge.embedder.google import GeminiEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.pgvector import PgVector, SearchType
from upsc_platform.ingestion.config import UPSCConfig, SubjectConfig

logger = logging.getLogger(__name__)


class BaseSubjectRAG(ABC):
    """
    Abstract base class for UPSC subject RAG systems

    Provides common functionality for:
    - Knowledge base setup
    - Content loading and processing
    - Search and retrieval
    - Metadata enhancement
    - Performance monitoring
    """

    def __init__(self, subject_name: str, config: UPSCConfig):
        self.subject_name = subject_name
        self.config = config
        self.subject_config = config.get_subject_config(subject_name)

        if not self.subject_config:
            raise ValueError(f"No configuration found for subject: {subject_name}")

        self.knowledge_base = None
        self.vector_db = None
        self._setup_vector_db()
        self._stats = {
            'queries_processed': 0,
            'avg_response_time': 0.0,
            'cache_hits': 0,
            'cache_misses': 0,
            'documents_loaded': 0,
            'files_processed': 0
        }

        logger.info(f"Initialized {self.subject_name} RAG system")

    def _setup_vector_db(self):
        """Set up the per-subject pgvector store backed by Gemini embeddings.

        Uses agno's first-class GeminiEmbedder with batching enabled so that
        bulk ingestion goes through batchEmbedContents (one HTTP call per
        batch_size texts) instead of one HTTP call per text. task_type is set
        to RETRIEVAL_DOCUMENT — the same task_type must be used at both
        ingest and query time for cosine similarity to be meaningful, so the
        retrieval-side wrapper (agentic_rag_tool) uses RETRIEVAL_DOCUMENT too.
        """
        try:
            table_name = f"{self.config.table_name}_{self.subject_name.lower()}"

            embedder = GeminiEmbedder(
                id="gemini-embedding-001",
                dimensions=3072,
                task_type="RETRIEVAL_DOCUMENT",
                enable_batch=True,
                batch_size=int(os.getenv("EMBEDDING_BATCH_SIZE", "100")),
            )

            self.vector_db = PgVector(
                table_name=table_name,
                db_url=self.config.db_url,
                search_type=getattr(SearchType, self.config.search_type, SearchType.hybrid),
                embedder=embedder,
            )
            logger.info(
                f"Vector database for {self.subject_name} initialized: {table_name} "
                f"(model=gemini-embedding-001, dim=3072, batch={embedder.batch_size})"
            )
        except Exception as e:
            logger.error(f"Failed to initialize vector database for {self.subject_name}: {e}")
            raise

    def setup_knowledge_base(self) -> Knowledge:
        """Setup knowledge base for this subject.

        In agno 2.x, Knowledge no longer accepts a path or num_documents at
        construction time. Content is inserted per-document via insert() /
        ainsert(). contents_db is left None — the older ingestion flow never
        tracked content state, so omitting it preserves the same semantics.
        """
        try:
            self.knowledge_base = Knowledge(
                vector_db=self.vector_db,
                max_results=self.config.num_documents,
            )
            logger.info(f"Knowledge base initialized for {self.subject_name}")
            return self.knowledge_base
        except Exception as e:
            logger.error(f"Failed to setup knowledge base for {self.subject_name}: {e}")
            raise

    @abstractmethod
    def get_data_path(self) -> str:
        pass

    @abstractmethod
    def enhance_metadata(self, metadata: Dict[str, Any], content: str) -> Dict[str, Any]:
        pass

    def load_data(self, recreate: bool = False, upsert: bool = True) -> None:
        try:
            start_time = time.time()
            data_path = Path(self.get_data_path())

            if recreate and self.vector_db:
                logger.info(f"Dropping vector table for {self.subject_name} if it exists...")
                try:
                    self.vector_db.drop()
                    logger.info(f"Table for {self.subject_name} dropped.")
                except Exception as e:
                    logger.error(f"Failed to drop table for {self.subject_name}: {e}")
                    raise
                self.vector_db.create()
                logger.info(f"Recreated empty table for {self.subject_name}.")

            if not data_path.exists():
                logger.warning(f"Data path does not exist for {self.subject_name}: {data_path}")
                return

            data_files = self._get_data_files(data_path)

            if not data_files:
                logger.warning(f"No data files found for {self.subject_name} in {data_path}")
                return

            total_docs_loaded = 0
            for data_file in data_files:
                docs_in_file = self._load_single_file(data_file, upsert=upsert)
                total_docs_loaded += docs_in_file

            load_time = time.time() - start_time
            self._stats['documents_loaded'] = total_docs_loaded
            self._stats['files_processed'] = len(data_files)

            logger.info(
                f"Loaded {self._stats['documents_loaded']} documents from "
                f"{self._stats['files_processed']} files for {self.subject_name} "
                f"in {load_time:.2f} seconds"
            )

        except Exception as e:
            logger.error(f"Failed to load data for {self.subject_name}: {e}")
            raise

    def _get_data_files(self, data_path: Path) -> List[Path]:
        return list(data_path.glob("*.json"))

    def _load_single_file(self, data_file: Path, upsert: bool = True) -> int:
        """Load one JSON book file as a single batch into the vector DB.

        Each top-level entry in the JSON is one PDF page; we map each to one
        agno Document and hand the whole list to PgVector.upsert in a single
        call. This bypasses agno.Knowledge.insert (which uses content_hash
        for content tracking and treats each call as the same logical
        content, causing every iteration to overwrite the prior one) and
        instead uses the vector-store-level upsert that just batch-embeds
        and writes rows.
        """
        try:
            logger.info(f"Processing {self.subject_name} file: {data_file.name}")

            with open(data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if not isinstance(data, list):
                logger.error(f"Expected a list in {data_file.name}, got {type(data)}. Skipping.")
                return 0

            file_hash = hashlib.sha256(str(data_file.resolve()).encode()).hexdigest()
            ts = time.time()

            documents: List[Document] = []
            for idx, item in enumerate(data):
                if 'page_content' not in item or 'metadata' not in item:
                    continue
                content = item['page_content']
                if not isinstance(content, str) or not content.strip():
                    continue
                meta = self.enhance_metadata(item['metadata'], content)
                meta['source_file'] = data_file.name
                meta['load_timestamp'] = ts
                page_no = meta.get('page_no', idx)
                documents.append(
                    Document(
                        content=content,
                        name=f"{data_file.stem}-p{page_no}",
                        meta_data=meta,
                        content_id=f"{file_hash}:{idx}",
                    )
                )

            if not documents:
                logger.warning(f"No valid page records in {data_file.name}.")
                return 0

            # Async path activates the batched embedder (one HTTP call per
            # batch_size texts). The sync path embeds doc-by-doc, which on
            # 9k-page books costs an extra ~90x in API requests.
            embedder_batch = getattr(self.vector_db.embedder, "batch_size", 100)
            op = self.vector_db.async_upsert if upsert else self.vector_db.async_insert
            asyncio.run(op(
                content_hash=file_hash,
                documents=documents,
                batch_size=embedder_batch,
            ))

            logger.info(f"Wrote {len(documents)} documents from {data_file.name}")
            return len(documents)

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {data_file.name}: {e}. Skipping file.")
            return 0
        except Exception as e:
            logger.error(f"Error processing {data_file.name} for {self.subject_name}: {e}")
            return 0

    def search(
        self,
        query: str,
        limit: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict]:
        if not self.knowledge_base:
            raise ValueError(f"Knowledge base not initialized for {self.subject_name}")

        try:
            start_time = time.time()
            search_limit = limit or self.config.num_documents

            subject_filters = filters or {}
            subject_filters['subject'] = self.subject_name

            results = self.vector_db.search(
                query=query,
                limit=search_limit,
                filters=subject_filters
            )

            search_time = time.time() - start_time
            self._update_search_stats(search_time)

            logger.debug(
                f"{self.subject_name} search completed in {search_time:.3f}s, "
                f"found {len(results)} results"
            )

            return results

        except Exception as e:
            logger.error(f"Search failed for {self.subject_name}: {e}")
            raise

    def get_related_topics(self, topic: str) -> List[str]:
        return self.subject_config.cross_subject_topics

    def analyze_content_coverage(self, topic: str) -> Dict[str, Any]:
        try:
            results = self.search(topic, limit=10)
            coverage_score = min(1.0, len(results) / 10.0)

            return {
                'subject': self.subject_name,
                'topic': topic,
                'coverage_score': coverage_score,
                'relevant_documents': len(results),
                'confidence': 'high' if coverage_score > 0.7 else 'medium' if coverage_score > 0.3 else 'low'
            }

        except Exception as e:
            logger.error(f"Coverage analysis failed for {self.subject_name}: {e}")
            return {
                'subject': self.subject_name,
                'topic': topic,
                'coverage_score': 0.0,
                'relevant_documents': 0,
                'confidence': 'low',
                'error': str(e)
            }

    def _update_search_stats(self, response_time: float):
        self._stats['queries_processed'] += 1
        current_avg = self._stats['avg_response_time']
        new_avg = (current_avg * (self._stats['queries_processed'] - 1) + response_time) / self._stats['queries_processed']
        self._stats['avg_response_time'] = new_avg

    def get_stats(self) -> Dict[str, Any]:
        return {
            'subject_name': self.subject_name,
            'gs_papers': [paper.value for paper in self.subject_config.gs_papers],
            'priority': self.subject_config.priority,
            'data_sources': self.subject_config.data_sources,
            'performance_stats': self._stats.copy(),
            'knowledge_base_initialized': self.knowledge_base is not None,
            'vector_db_initialized': self.vector_db is not None
        }

    def __str__(self) -> str:
        return f"{self.subject_name}RAG(documents={self._stats['documents_loaded']}, queries={self._stats['queries_processed']})"

    def __repr__(self) -> str:
        return f"BaseSubjectRAG(subject='{self.subject_name}', config={self.config.table_name})"
