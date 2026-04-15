# lgu_ai_app/views.py

import json
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .rag_engine import get_answer, load_and_index_documents

def chat_page(request):
    """Render the chat UI"""
    return render(request, "chat.html")

@csrf_exempt
def chat_api(request):
    """API endpoint - receives question, returns answer"""
    if request.method == "POST":
        data = json.loads(request.body)
        question = data.get("question", "")
        if not question:
            return JsonResponse({"error": "No question provided"}, status=400)
        answer = get_answer(question)
        return JsonResponse({"answer": answer})
    return JsonResponse({"error": "POST only"}, status=405)

@csrf_exempt
def index_documents(request):
    """Admin endpoint to re-index documents"""
    if request.method == "POST":
        load_and_index_documents()
        return JsonResponse({"status": "Documents indexed successfully!"})
    return JsonResponse({"error": "POST only"}, status=405)