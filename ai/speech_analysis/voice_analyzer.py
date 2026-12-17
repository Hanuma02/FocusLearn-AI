"""
FocusLearn AI - Speech & Voice Focus Analysis Engine
Analyzes spoken phrases to determine whether conversation is study-related, collaborative learning,
or off-topic distraction (e.g. gaming, casual phone calls, idle banter).
"""
import re

class VoiceFocusAnalyzer:
    def __init__(self):
        # Academic & Study Vocabulary Lexicon
        self.study_keywords = {
            "algorithm", "code", "function", "variable", "class", "loop", "error", "bug", "syntax",
            "equation", "formula", "derivative", "integral", "matrix", "vector", "theorem", "proof",
            "physics", "chemistry", "biology", "history", "chapter", "lecture", "homework", "assignment",
            "exam", "quiz", "test", "question", "problem", "solution", "calculate", "derive", "explain",
            "understand", "concept", "definition", "why does", "how to", "because", "notes", "read",
            "page", "section", "hypothesis", "analysis", "data", "database", "query", "python", "java",
            "react", "logic", "proof", "example", "exercise", "textbook", "professor", "teacher"
        }

        # Distraction, Gaming & Casual Banter Lexicon
        self.distraction_keywords = {
            "game", "gaming", "play", "match", "score", "kill", "pubg", "freefire", "cod", "fortnite",
            "minecraft", "roblox", "deadshot", "movie", "series", "netflix", "trailer", "song", "music",
            "reel", "tiktok", "instagram", "post", "meme", "funny", "party", "gossip", "hangout",
            "bro what are you doing", "what's up", "bro", "dude", "shopping", "discount", "buy", "price",
            "food", "pizza", "burger", "order", "delivery", "bored", "sleepy", "tired of this",
            "phone call", "call you later", "wanna play", "join lobby"
        }

    def analyze_transcript(self, text, subject_context=""):
        """
        Analyzes transcript text.
        Returns:
            dict containing:
            - classification: 'STUDY_RELATED' | 'DISTRACTION_CONVERSATION' | 'CASUAL_CHAT' | 'INCONCLUSIVE'
            - confidence: float
            - is_distraction: bool
            - study_matches: list
            - distraction_matches: list
            - feedback_message: str
        """
        if not text or len(text.strip()) < 3:
            return {
                "classification": "INCONCLUSIVE",
                "confidence": 0.5,
                "is_distraction": False,
                "study_matches": [],
                "distraction_matches": [],
                "feedback_message": "Ambient speech fragment too short to classify."
            }

        text_lower = text.lower()
        words = set(re.findall(r'\b\w+\b', text_lower))

        study_matches = [w for w in self.study_keywords if w in text_lower]
        distraction_matches = [w for w in self.distraction_keywords if w in text_lower]

        # Contextual subject bonus
        if subject_context and subject_context.lower() in text_lower:
            study_matches.append(subject_context.lower())

        s_count = len(study_matches)
        d_count = len(distraction_matches)

        if d_count > s_count:
            conf = min(0.95, 0.65 + (d_count * 0.10))
            return {
                "classification": "DISTRACTION_CONVERSATION",
                "confidence": round(conf, 2),
                "is_distraction": True,
                "study_matches": study_matches,
                "distraction_matches": distraction_matches,
                "feedback_message": f"Off-topic conversation detected (matched: {', '.join(distraction_matches[:3])}). Please refocus on your study material."
            }
        elif s_count > 0 and s_count >= d_count:
            conf = min(0.95, 0.70 + (s_count * 0.08))
            return {
                "classification": "STUDY_RELATED",
                "confidence": round(conf, 2),
                "is_distraction": False,
                "study_matches": study_matches,
                "distraction_matches": distraction_matches,
                "feedback_message": "Active study explanation / academic discussion recognized."
            }
        elif len(words) >= 6:
            # Multi-sentence speech with no academic keywords -> likely idle conversation
            return {
                "classification": "CASUAL_CHAT",
                "confidence": 0.75,
                "is_distraction": True,
                "study_matches": [],
                "distraction_matches": [],
                "feedback_message": "Sustained non-academic conversation detected during focus sprint."
            }
        else:
            return {
                "classification": "INCONCLUSIVE",
                "confidence": 0.60,
                "is_distraction": False,
                "study_matches": [],
                "distraction_matches": [],
                "feedback_message": "Speech captured; context currently neutral."
            }

voice_analyzer = VoiceFocusAnalyzer()
