"""Unit tests for Vector RAG Engine."""

import pytest
from crypto_pulse.rag.vector_rag import VectorRAGEngine


def test_vector_rag_indexing_and_query():
    rag = VectorRAGEngine()
    rag.index_document("doc1", "Bitcoin price spikes above $95,000 in heavy volume.", {"source": "news"})
    rag.index_document("doc2", "Ethereum gas fees drop during low volatility period.", {"source": "news"})

    hits = rag.query("Bitcoin price volume", top_k=1)
    assert len(hits) == 1
    assert hits[0]["id"] == "doc1"


def test_vector_rag_empty_query():
    rag = VectorRAGEngine()
    hits = rag.query("", top_k=2)
    assert hits == []
