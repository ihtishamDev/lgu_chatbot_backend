# lgu_ai_app/rag_engine.py

import os
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_ollama import OllamaLLM
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from docx import Document
from langchain_core.documents import Document as LangchainDocument
import openpyxl

# ── PATHS ────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE_DIR, "documents")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_db")

# ── LOADERS FOR EACH FILE TYPE ───────────────────────────────

def load_pdf(path):
    """Load PDF file"""
    loader = PyPDFLoader(path)
    return loader.load()

def load_docx(path):
    """Load Word document"""
    doc = Document(path)
    full_text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
    return [LangchainDocument(page_content=full_text, metadata={"source": path})]

def load_excel(path):
    """Load Excel file"""
    wb = openpyxl.load_workbook(path)
    all_text = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        sheet_text = f"Sheet: {sheet}\n"
        for row in ws.iter_rows(values_only=True):
            row_text = " | ".join([str(cell) for cell in row if cell is not None])
            if row_text.strip():
                sheet_text += row_text + "\n"
        all_text.append(sheet_text)
    full_text = "\n\n".join(all_text)
    return [LangchainDocument(page_content=full_text, metadata={"source": path})]

def load_txt(path):
    """Load plain text file"""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    return [LangchainDocument(page_content=content, metadata={"source": path})]

# ── SUPPORTED FILE TYPES ─────────────────────────────────────
LOADERS = {
    ".pdf":  load_pdf,
    ".docx": load_docx,
    ".xlsx": load_excel,
    ".xls":  load_excel,
    ".txt":  load_txt,
}

# ── MAIN INDEX FUNCTION ───────────────────────────────────────
def load_and_index_documents():
    """Load ALL supported files from documents/ folder and index in ChromaDB"""
    all_docs = []
    loaded_files = []
    skipped_files = []

    for filename in os.listdir(DOCS_DIR):
        ext = os.path.splitext(filename)[1].lower()
        path = os.path.join(DOCS_DIR, filename)

        if ext in LOADERS:
            try:
                docs = LOADERS[ext](path)
                all_docs.extend(docs)
                loaded_files.append(filename)
                print(f"✅ Loaded: {filename}")
            except Exception as e:
                skipped_files.append(filename)
                print(f"❌ Failed: {filename} → {e}")
        else:
            skipped_files.append(filename)
            print(f"⚠️  Skipped (unsupported): {filename}")

    if not all_docs:
        print("❌ No documents found! Add files to lgu_ai_app/documents/ folder")
        return None

    # Split into chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )
    chunks = splitter.split_documents(all_docs)

    # Embeddings
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

    # Save to ChromaDB
    vectorstore = Chroma.from_documents(
        chunks,
        embeddings,
        persist_directory=CHROMA_DIR
    )

    print(f"\n🎉 Indexing Complete!")
    print(f"📁 Files loaded:   {loaded_files}")
    print(f"⚠️  Files skipped:  {skipped_files}")
    print(f"📄 Total chunks:   {len(chunks)}")

    return vectorstore

# ── GET VECTORSTORE ───────────────────────────────────────────
def get_vectorstore():
    """Load existing ChromaDB"""
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    return Chroma(
        persist_directory=CHROMA_DIR,
        embedding_function=embeddings
    )

# ── GET ANSWER ────────────────────────────────────────────────
def get_answer(question: str) -> str:
    """Get answer from RAG pipeline"""
    try:
        vectorstore = get_vectorstore()
        retriever = vectorstore.as_retriever(search_kwargs={"k": 3})

        llm = OllamaLLM(model="llama3.2", temperature=0.2)

        prompt = PromptTemplate.from_template("""
You are LGU AI Assistant. Use the context below to answer the question accurately.
If the answer is not in the context, say "I don't have that information."

Context: {context}

Question: {question}

Answer:""")

        chain = (
            {"context": retriever, "question": RunnablePassthrough()}
            | prompt
            | llm
            | StrOutputParser()
        )

        return chain.invoke(question)

    except Exception as e:
        return f"Error: {str(e)}"