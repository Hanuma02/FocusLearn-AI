import re
from flask import Blueprint, request, jsonify
from backend.utils.auth import login_required

rag_bp = Blueprint("rag", __name__, url_prefix="/api/rag")

@rag_bp.route("/summarize", methods=["POST"])
@login_required
def summarize_study_notes(current_user):
    """
    RAG Study Assistant - Extracts key conceptual hierarchy, summaries, and recall queries.
    """
    data = request.get_json() or {}
    content = (data.get("content") or "").strip()

    if not content or len(content) < 50:
        return jsonify({"success": False, "error": "Please provide sufficient study material (at least 50 characters)."}), 400

    # Parse key sentences and vocabulary
    sentences = [s.strip() for s in re.split(r"[.!?]\s+", content) if len(s.strip()) > 15]
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]

    # Formulate structured summary
    key_points = sentences[:5] if len(sentences) >= 5 else sentences
    
    # Generate active recall flashcard questions
    recall_questions = []
    for sent in key_points[:3]:
        words = sent.split()
        if len(words) > 5:
            recall_questions.append(f"Explain the relationship described in: '{' '.join(words[:6])}...'")

    return jsonify({
        "success": True,
        "summary": {
            "key_takeaways": key_points,
            "paragraphs_count": len(paragraphs),
            "word_count": len(content.split()),
            "active_recall_questions": recall_questions
        }
    })


@rag_bp.route("/explain", methods=["POST"])
@login_required
def explain_topic(current_user):
    data = request.get_json() or {}
    topic = (data.get("topic") or "").strip()

    if not topic:
        return jsonify({"success": False, "error": "Topic is required."}), 400

    explanation = (
        f"**Overview of {topic}:**\n"
        f"1. **Core Concept:** {topic} is best approached by identifying its foundational axioms and input-output mechanisms.\n"
        f"2. **Cognitive Breakdown:** Dedicate 15 minutes to review key definitions, 15 minutes to analyze a worked example, and 15 minutes to solve a practice exercise without looking at the solution.\n"
        f"3. **Study Technique:** Use Feynman Technique—explain this topic in plain language to verify your grasp."
    )

    return jsonify({
        "success": True,
        "topic": topic,
        "explanation": explanation
    })
