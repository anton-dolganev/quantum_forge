import argparse
import time
import shutil
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_text_splitters import RecursiveCharacterTextSplitter

KNOWLEDGE_BASE_DIR = Path("../knowledge_base")
CHROMA_PERSIST_DIR = Path("chroma_db")
COLLECTION_NAME    = "synth_flux_kb"

EMBEDDING_MODEL    = "all-MiniLM-L6-v2 (chromadb default, ONNX)"
EMBEDDING_DIM      = 384

CHUNK_SIZE         = 800
CHUNK_OVERLAP      = 100

def load_and_chunk() -> tuple[list[str], list[dict], list[str]]:
    """
    Returns:
        texts     — list of chunk text strings
        metadatas — list of metadata dicts (one per chunk)
        ids       — list of unique chunk IDs
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    texts, metadatas, ids = [], [], []
    counter: dict[str, int] = {}

    for path in sorted(KNOWLEDGE_BASE_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")

        # Extract fictional title from first # heading
        title = path.stem
        for line in raw.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break

        chunks = splitter.split_text(raw)
        for chunk in chunks:
            counter[path.name] = counter.get(path.name, 0) + 1
            idx = f"{path.stem}::chunk_{counter[path.name]:03d}"

            texts.append(chunk)
            metadatas.append({
                "source":   path.name,
                "title":    title,
                "filepath": str(path.resolve()),
                "chunk_id": idx,
            })
            ids.append(idx)

    return texts, metadatas, ids

def build_index(rebuild: bool = False) -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(CHROMA_PERSIST_DIR))
    ef     = DefaultEmbeddingFunction()

    # Check existing
    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        if not rebuild:
            print(f"Index already exists ({CHROMA_PERSIST_DIR}). Use --rebuild to recreate.")
            return client.get_collection(name=COLLECTION_NAME, embedding_function=ef)
        client.delete_collection(COLLECTION_NAME)
        print("Old collection deleted.")

    print("Loading and chunking documents...")
    texts, metadatas, ids = load_and_chunk()
    print(f"  {len(ids)} chunks from {len(set(m['source'] for m in metadatas))} documents.")

    print(f"\nEmbedding model : {EMBEDDING_MODEL}")
    print(f"Embedding dim   : {EMBEDDING_DIM}")
    print("Building ChromaDB index (first run downloads ~22 MB model)...")

    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    t0 = time.time()

    BATCH = 500
    for i in range(0, len(texts), BATCH):
        batch_end = min(i + BATCH, len(texts))
        collection.add(
            documents=texts[i:batch_end],
            metadatas=metadatas[i:batch_end],
            ids=ids[i:batch_end],
        )
        print(f"  Indexed {batch_end}/{len(texts)} chunks...")

    elapsed = time.time() - t0
    print(f"\nIndex built in {elapsed:.1f}s")
    print(f"  Total chunks : {collection.count()}")
    print(f"  Persisted to : {CHROMA_PERSIST_DIR.resolve()}")

    return collection

def run_test_queries(collection: chromadb.Collection) -> None:
    test_queries = [
        "Who is Xarn Velgor and what is his role in the Dominion Pact?",
        "What is Synth Flux and how do Velorians use it?",
        "Describe the Void Core weapon and how it was destroyed.",
    ]

    print("\n" + "=" * 60)
    print("TEST QUERIES")
    print("=" * 60)

    for query in test_queries:
        print(f"\nQuery: {query}")
        results = collection.query(
            query_texts=[query],
            n_results=3,
            include=["documents", "metadatas", "distances"],
        )
        docs      = results["documents"][0]
        metas     = results["metadatas"][0]
        distances = results["distances"][0]

        for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances), 1):
            snippet = doc[:200].replace("\n", " ")
            score   = 1 - dist  # cosine similarity
            print(f"  [{i}] {meta['chunk_id']}  (score={score:.3f})")
            print(f"       {snippet}...")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true",
                        help="Drop and recreate the index from scratch")
    args = parser.parse_args()

    collection = build_index(rebuild=args.rebuild)
    run_test_queries(collection)
