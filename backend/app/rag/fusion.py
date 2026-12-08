"""Rank fusion: Reciprocal Rank Fusion (RRF) to combine retrieval results."""

from __future__ import annotations

from typing import Any


class RankFusion:
    """Combine rankings from multiple retrieval methods using RRF.

    RRF(d) = Σ 1 / (k + rank_r(d)) for each ranking r in R

    Where k is a ranking constant (default 60).
    """

    def __init__(self, k: int = 60) -> None:
        self.k = k

    def fuse(self, *result_lists: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Fuse multiple ranked result lists into a single ranking.

        Each result must have a 'chunk_id' key for deduplication.

        Args:
            result_lists: Two or more ranked lists of result dicts.

        Returns:
            Fused list sorted by RRF score descending.
        """
        rrf_scores: dict[str, float] = {}
        doc_map: dict[str, dict[str, Any]] = {}

        for results in result_lists:
            for rank, doc in enumerate(results):
                chunk_id = doc.get("chunk_id", str(rank))
                rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (1.0 / (self.k + rank + 1))
                # Keep the richest version of the document data
                if chunk_id not in doc_map:
                    doc_map[chunk_id] = doc.copy()
                else:
                    # Merge retrieval methods
                    existing_method = doc_map[chunk_id].get("retrieval_method", "")
                    new_method = doc.get("retrieval_method", "")
                    if new_method and new_method not in existing_method:
                        doc_map[chunk_id]["retrieval_method"] = (
                            f"{existing_method}+{new_method}" if existing_method else new_method
                        )

        # Sort by RRF score
        sorted_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)

        fused = []
        for chunk_id in sorted_ids:
            doc = doc_map[chunk_id]
            doc["rrf_score"] = rrf_scores[chunk_id]
            fused.append(doc)

        return fused
