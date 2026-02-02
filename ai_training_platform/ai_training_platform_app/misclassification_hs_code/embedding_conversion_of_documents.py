# convert documents into embedding
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")


# load the variable documents
from table_rows_to_text import documents_final
documents=documents_final()
print(documents[0])
print(documents[1])
print(type(documents))
# # how to do the embeddings? -> row wise or paragraph wise or semantic wise
embeddings=embed_model.get_text_embedding_batch(documents,show_progress=True) #row-wise embeddings

print(len(embeddings))
print(len(embeddings[0]))

# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)


# nodes = splitter.get_nodes_from_documents(documents)


# final_chunks = [node.get_text() for node in nodes]
# # store embeddings in the vector database




# # create a collection in the qdrant db so that it stores the embeddings
