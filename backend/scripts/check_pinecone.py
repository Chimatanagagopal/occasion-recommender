"""Safely check configured Pinecone connectivity without displaying credentials."""

from app.core.config import get_settings


def main() -> None:
    """Print Pinecone connectivity metadata without exposing the API key."""
    settings = get_settings()
    if not settings.pinecone_api_key:
        print("no key configured")
        return

    connected = False
    exists = False
    vector_count = 0
    try:
        from pinecone import Pinecone

        client = Pinecone(api_key=settings.pinecone_api_key)
        names = set(client.list_indexes().names())
        exists = settings.pinecone_index in names
        if exists:
            stats = client.Index(settings.pinecone_index).describe_index_stats()
            namespaces = getattr(stats, "namespaces", {}) or {}
            namespace = namespaces.get(settings.pinecone_namespace)
            if namespace is not None:
                vector_count = int(
                    getattr(namespace, "vector_count", 0)
                )
        connected = True
    except Exception:
        connected = False

    print(f"connected: {'yes' if connected else 'no'}")
    print(f"index name: {settings.pinecone_index}")
    print(f"exists: {'yes' if exists else 'no'}")
    print(f"vector count: {vector_count}")


if __name__ == "__main__":
    main()
