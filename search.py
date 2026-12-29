"""Find the passages closest in meaning to a question."""
from functools import lru_cache

from langchain_core.vectorstores import InMemoryVectorStore

from build_index import INDEX_DIR
from models import embeddings


@lru_cache
def load(strategy):
    path = INDEX_DIR / f"{strategy}.json"
    if not path.exists():
        raise SystemExit("No index yet. Run build_index.py first.")
    return InMemoryVectorStore.load(str(path), embeddings())


def search(question, strategy="by_rule", top=5):
    found = load(strategy).similarity_search_with_score(question, k=top)  # cosine similarity
    return [{"rules": doc.metadata["rules"], "text": doc.page_content, "score": score}
            for doc, score in found]


@lru_cache
def rule_texts():
    """The full text of every rule, for showing what a citation refers to."""
    texts = {}
    for item in load("by_rule").store.values():
        rule, body = item["metadata"]["rules"][0], item["text"].split("\n", 1)[1]
        texts[rule] = f"{texts[rule]}\n{body}" if rule in texts else body
    return texts
