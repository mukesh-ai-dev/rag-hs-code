
# Language detection and translation imports
from langdetect import detect
from deep_translator import GoogleTranslator

from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core import (
    SimpleDirectoryReader,
    Settings,
    VectorStoreIndex,
    StorageContext,
    Document,
    load_index_from_storage
)
from llama_index.llms.ollama import Ollama
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.chat_engine import CondensePlusContextChatEngine
from llama_index.core.llms import ChatMessage, MessageRole


# Initialize LLM and Embedding
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
print(f"LLM initialized: {llm}")
print("\n \n")
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
Settings.embed_model = embed_model
splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)


from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
# query paper_developer collection and get the top 5 chunks for a query
qdrant_client = QdrantClient(url="http://localhost:6333")
print("Qdrant Client: ", qdrant_client)
print("\n \n")
# get list of collections
collections = qdrant_client.get_collections()
print("Collections: ", collections)
print("\n \n")
#Collections:  collections=[CollectionDescription(name='paper_eBooks'), 
#CollectionDescription(name='paper_RiskEngine'), CollectionDescription(name='paper_developer'), 
#CollectionDescription(name='paper_User'), CollectionDescription(name='paper_Employee')]

qdrant_vector_store = QdrantVectorStore(client=qdrant_client, collection_name="paper_eBooks", enable_hybrid=True,batch_size=20)

# Get collection info including size
collection_info = qdrant_client.get_collection("paper_eBooks")
print("Collection Info for paper_eBooks:")
print(f"  - Collection Name: {collection_info.config.params}")
print(f"  - Points Count (Size): {collection_info.points_count}")
print(f"  - Vectors Count: {collection_info.vectors_count}")
print(f"  - Indexed Vectors Count: {collection_info.indexed_vectors_count}")
print(f"  - Status: {collection_info.status}")
print("\n \n")

# vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )
print("Qdrant Vector Store: ", qdrant_vector_store)
print("\n \n")
index = VectorStoreIndex.from_vector_store(qdrant_vector_store)
print("Index: ",index)
print("\n \n")
#what is the index? it is a vector store index that is loaded from the qdrant vector store
print("Index loaded \n \n")
retriever = index.as_retriever()
# embedding model for the retriever
print("Retriever: ", retriever)

# return CondensePlusContextChatEngine.from_defaults(
#             retriever=self.index.as_retriever(),
#             llm=llm,
#             system_prompt=SYSTEM_PROMPT,
#             memory=self.user_memories[session_id]
#         )

def test_retrieval(query_text: str):
    # Create retriever with top_k
    retriever = index.as_retriever()
    # Retrieve nodes    
    retrieved_nodes = retriever.retrieve(query_text)
    print("Retrieved nodes: ", retrieved_nodes)
    print("Length of retrived nodes")
    # Display the results
    print(f"\n{'='*80}")
    print(f"Query: {query_text}")
    print(f"{'='*80}\n")
    
    results = []
    for idx, node in enumerate(retrieved_nodes, 1):
        score = node.score if hasattr(node, 'score') else 'N/A'
        text = node.text if hasattr(node, 'text') else str(node.node.text)
        
        print(f"--- Chunk {idx} (Score: {score}) ---")
        print(f"{text}")  # Show first 500 chars
        #print(f"{text[:500]}...")  # Show first 500 chars
        print(f"\nFull length: {len(text)} characters\n")
        
        results.append({
            'rank': idx,
            'score': score,
            'text': text,
            'length': len(text)
        })
    
    return results

if __name__ == "__main__":
    #print(test_retrieval("According to Built to Last, what does the principle Preserve the Core and Stimulate Progress mean, and how do visionary companies apply it in practice?"))
    #print(test_retrieval("what is the hs code for vehicles"))
    print(test_retrieval("what is the jafza about?"))
    print(test_retrieval("what is the hs code for vehicles?"))
    