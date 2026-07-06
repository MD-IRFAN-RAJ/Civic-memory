import os
import requests
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"
HEADERS = {
    "Authorization": "Bearer mock-google-token"
}

def run_checks():
    print("=== Checking Backend Status ===")
    try:
        res = requests.get(f"{BASE_URL}/", timeout=5)
        print("Root Status:", res.status_code, res.json())
    except Exception as e:
        print("Failed to reach backend root. Ensure uvicorn is running on port 8000. Error:", e)
        return

    print("\n=== Simulating Document Process (OCR & Knowledge Extraction) ===")
    uploads_dir = "uploads"
    if not os.path.exists(uploads_dir):
        print(f"Uploads directory '{uploads_dir}' does not exist.")
        return
        
    pdf_files = [f for f in os.listdir(uploads_dir) if f.endswith(".pdf")]
    if not pdf_files:
        print("No uploaded PDF found to process. Please upload a PDF file using the frontend first.")
        return
        
    # Use one of the real uploaded PDFs for verification
    test_pdf = os.path.join(uploads_dir, pdf_files[0])
    print(f"Processing PDF file: {test_pdf}...")
    
    with open(test_pdf, "rb") as f:
        files = {"file": (os.path.basename(test_pdf), f, "application/pdf")}
        res = requests.post(f"{BASE_URL}/process", files=files, headers=HEADERS, timeout=30)
        print("Process Response Code:", res.status_code)
        if res.status_code == 200:
            data = res.json()
            text = data.get("text", "")
            print("Extracted Text Snippet:\n", text[:250] + "...")
        else:
            print("Process Failed:", res.text)
            return

    print("\n=== Simulating Query (RAG Pipeline) ===")
    question = "Is headphone allowed?"
    print(f"Asking question: '{question}'...")
    res = requests.post(f"{BASE_URL}/query", json={"question": question}, headers=HEADERS, timeout=30)
    print("Query Response Code:", res.status_code)
    if res.status_code == 200:
        data = res.json()
        print("\nGenerated Answer:")
        print(data.get("answer"))
        print(f"\nWhy: {data.get('why')}")
        print(f"Evidence Excerpt: {data.get('evidence')}")
        print(f"Source Document: {data.get('source')}")
        print(f"Page: {data.get('page')}")
        print(f"Related Policies: {', '.join(data.get('related_policies') or [])}")
        print(f"Related Decisions: {', '.join(data.get('related_decisions') or [])}")
        print(f"\nConfidence Score: {int(data.get('confidence', 0) * 100)}%")
        print("\nCitations / Sources:")
        sources = data.get("sources", [])
        for i, src in enumerate(sources):
            print(f"{i+1}. Source Title: {src.get('source_title') or src.get('title')}")
            print(f"   Excerpt: {src.get('snippet') or src.get('summary')}")
    else:
        print("Query Failed:", res.text)

if __name__ == "__main__":
    run_checks()
