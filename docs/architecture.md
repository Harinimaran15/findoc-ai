# Architecture

## Document processing workflow
![Financial document processing workflow](images/architecture-1.png)

## RAG workflow
![RAG workflow](images/architecture-2.png)

## Technology layers
![Technology architecture diagram](images/architecture-3.png)

## Text version

```mermaid
flowchart LR
  U[Streamlit UI] -->|HTTP| A[FastAPI]
  A --> V[File validation]
  V --> O[PyMuPDF text / Tesseract OCR]
  O --> G[Gemini via LangChain<br/>structured output]
  G --> P[Pydantic validation<br/>+ financial checks]
  P --> S[(SQLite)]
  O --> C[Chunking] --> E[Sentence Transformers] --> S
  S -->|vectors| F[FAISS search]
  Q[Question] --> F --> R[Gemini answer<br/>grounded in chunks] --> U
```
