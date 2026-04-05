import os
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

CHROMA_PERSIST_DIR = Path(__file__).parent.parent / "Task_3" / "chroma_db"
COLLECTION_NAME    = "synth_flux_kb"
LLM_MODEL          = "llama-3.3-70b-versatile"
GROQ_BASE_URL      = "https://api.groq.com/openai/v1"
N_RESULTS          = 4 
MIN_SCORE          = 0.30

SYSTEM_PROMPT = """\
You are an expert assistant on the Synth Flux Chronicles universe.
When answering, always follow these steps explicitly:

1. Identify what the question is asking.
2. Review the provided context passages and note which are relevant.
3. Reason through the evidence step by step.
4. Formulate a clear, well-supported answer based only on the context.

If the context does not contain enough information, respond with exactly:
"I don't have enough information in the knowledge base to answer this question."

Write your reasoning steps before the final answer.\
"""

FEW_SHOT_EXAMPLES = [
    {
        "question": "What is Synth Flux and why is it important?",
        "answer": (
            "Step 1: The question asks for a definition and significance of Synth Flux.\n"
            "Step 2: The context describes Synth Flux as an omnipresent energy field.\n"
            "Step 3: Velorians harness it through training; Korrathi use its dark aspect.\n"
            "Answer: Synth Flux is an omnipresent energy field that binds all living things "
            "in the universe. It is central to both the Velorian Order (who channel it for "
            "peacekeeping) and the Korrathi (who exploit its destructive side)."
        ),
    },
    {
        "question": "Who destroyed the Void Core and how?",
        "answer": (
            "Step 1: The question asks who destroyed the Void Core and the method used.\n"
            "Step 2: The context mentions the Battle of Solara and Kaen Solrath.\n"
            "Step 3: Kaen fired a proton torpedo into the thermal exhaust port.\n"
            "Answer: Kaen Solrath destroyed the Void Core during the Battle of Solara by "
            "firing a proton torpedo into its thermal exhaust port, triggering a chain "
            "reaction that obliterated the station."
        ),
    },
]

class RAGPipeline:
    def __init__(self) -> None:
        client = chromadb.PersistentClient(path=str(CHROMA_PERSIST_DIR))
        ef = DefaultEmbeddingFunction()
        self.collection = client.get_collection(
            name=COLLECTION_NAME, embedding_function=ef
        )
        self.llm = OpenAI(
            api_key=os.getenv("GROQ_API_KEY"),
            base_url=GROQ_BASE_URL,
        )

    def retrieve(self, query: str) -> list[dict]:
        """Return top-N chunks with cosine similarity scores."""
        results = self.collection.query(
            query_texts=[query],
            n_results=N_RESULTS,
            include=["documents", "metadatas", "distances"],
        )
        chunks = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            chunks.append(
                {
                    "text":   doc,
                    "source": meta["chunk_id"],
                    "score":  round(1 - dist, 3),
                }
            )
        return chunks

    def _build_messages(self, query: str, chunks: list[dict]) -> list[dict]:
        context_block = "\n\n---\n\n".join(
            f"[{c['source']} | score={c['score']}]\n{c['text']}" for c in chunks
        )

        few_shot_block = ""
        for ex in FEW_SHOT_EXAMPLES:
            few_shot_block += f"Q: {ex['question']}\nA: {ex['answer']}\n\n"

        user_content = (
            "CONTEXT PASSAGES FROM THE KNOWLEDGE BASE:\n\n"
            f"{context_block}\n\n"
            "---\n\n"
            "EXAMPLES OF GOOD ANSWERS (follow this reasoning style):\n\n"
            f"{few_shot_block}"
            "---\n\n"
            f"Q: {query}\nA:"
        )

        return [
            {"role": "system",  "content": SYSTEM_PROMPT},
            {"role": "user",    "content": user_content},
        ]

    def answer(self, query: str) -> dict:
        """
        Full RAG pipeline.

        Returns:
            {
                "answer":  str,
                "sources": list[str],
                "scores":  list[float],
                "low_confidence": bool,
            }
        """
        chunks = self.retrieve(query)

        best_score = chunks[0]["score"] if chunks else 0.0
        if best_score < MIN_SCORE:
            return {
                "answer": (
                    "I don't have enough information in the knowledge base "
                    "to answer this question."
                ),
                "sources":        [],
                "scores":         [],
                "low_confidence": True,
            }

        messages = self._build_messages(query, chunks)
        response = self.llm.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            temperature=0.2,
        )

        return {
            "answer":         response.choices[0].message.content,
            "sources":        [c["source"] for c in chunks],
            "scores":         [c["score"]  for c in chunks],
            "low_confidence": False,
        }
