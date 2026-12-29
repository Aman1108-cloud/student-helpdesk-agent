"""The local Ollama models, through LangChain."""
from langchain_ollama import ChatOllama, OllamaEmbeddings

EMBED_MODEL = "nomic-embed-text"
CHAT_MODEL = "qwen3.5:4b"


class RuleEmbeddings(OllamaEmbeddings):
    """This embedding model expects to be told which texts are documents and
    which are questions. LangChain does not add that by itself."""

    def embed_documents(self, texts):
        return super().embed_documents([f"search_document: {t}" for t in texts])

    def embed_query(self, text):
        # Skip our own embed_documents, or the text would get both labels.
        return super().embed_documents([f"search_query: {text}"])[0]


def embeddings():
    return RuleEmbeddings(model=EMBED_MODEL)


def chat_model(name=CHAT_MODEL):
    return ChatOllama(model=name, temperature=0, reasoning=False, num_ctx=8192, num_predict=500)
