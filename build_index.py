"""Read the rules, cut them up both ways and save a LangChain vector store for each."""
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore

from chunking import STRATEGIES
from models import embeddings
from read_rules import read_all

INDEX_DIR = Path(__file__).parent / "index"
BATCH = 32


def main():
    rules = read_all()
    print(f"{len(rules)} rules")
    for name, split in STRATEGIES.items():
        chunks = split(rules)
        documents = [Document(page_content=c["text"], metadata={"rules": c["rules"]}) for c in chunks]
        store = InMemoryVectorStore(embeddings())
        for i in range(0, len(documents), BATCH):
            store.add_documents(documents[i:i + BATCH])
        store.dump(str(INDEX_DIR / f"{name}.json"))
        size = sum(len(c["text"]) for c in chunks) // len(chunks)
        print(f"{name}: {len(chunks)} passages, {size} characters on average")


if __name__ == "__main__":
    main()
