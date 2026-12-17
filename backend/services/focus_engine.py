"""
FocusLearn AI - AI Focus Improvement & Recovery Engine
Implements Focus Recovery Coach dialogue, distraction pattern analysis, and adaptive session scheduling.
"""
import datetime
from collections import defaultdict
from backend.database.models import db, StudySession, DistractionEvent, CoachRecommendation, FocusJournal

class FocusEngine:
    @staticmethod
    def get_coach_recovery_guidance(reason, session_id=None):
        """
        Provides non-judgmental, practical guidance based on student's self-reported recovery reason.
        """
        r_clean = (reason or "").lower()
        
        if "distracted" in r_clean:
            return {
                "title": "Gentle Realignment",
                "message": "Distractions are natural. Let's return to your current task with a gentle 15-minute focus sprint. Consider placing your phone face-down or closing inactive tabs.",
                "action": "resume_short_sprint",
                "suggested_duration": 15
            }
        elif "difficult" in r_clean or "hard" in r_clean:
            return {
                "title": "Cognitive Deconstruction",
                "message": "When a concept feels overwhelming, break it down. Read just one paragraph, review one example problem, or write down the specific question you're stuck on.",
                "action": "micro_step",
                "suggested_duration": 20
            }
        elif "tired" in r_clean or "fatigue" in r_clean:
            return {
                "title": "Restorative Pause",
                "message": "Studying through cognitive fatigue yields diminishing returns. Take a 5-minute break: stand up, drink a glass of water, and look at an object 20 feet away to rest your eyes.",
                "action": "smart_break",
                "suggested_duration": 5
            }
        elif "thinking" in r_clean or "pondering" in r_clean:
            return {
                "title": "Deep Contemplation Recognized",
                "message": "Quiet pauses and looking away often indicate deep cognitive problem-solving. Resuming your session with undisturbed focus.",
                "action": "continue_uninterrupted",
                "suggested_duration": None
            }
        elif "interrupted" in r_clean:
            return {
                "title": "Context Re-establishment",
                "message": "External interruptions happen. Take a breath, glance over the last sentence or formula you worked on, and jump back in when you're ready.",
                "action": "resume_immediately",
                "suggested_duration": None
            }
        elif "break" in r_clean:
            return {
                "title": "Scheduled Rest Interval",
                "message": "Starting your requested break. Relax your eyes and stretch your shoulders.",
                "action": "smart_break",
                "suggested_duration": 5
            }
        else:
            return {
                "title": "Focus Support",
                "message": "Let's regroup and continue with your study session.",
                "action": "resume",
                "suggested_duration": None
            }

    @staticmethod
    def analyze_patterns_and_recommend(user_id):
        """
        Analyzes historical session logs and distraction patterns to generate evidence-based recommendations.
        """
        recent_sessions = StudySession.query.filter_by(user_id=user_id).order_by(StudySession.started_at.desc()).limit(20).all()
        if len(recent_sessions) < 3:
            return [] # Need sufficient historical evidence

        recommendations = []
        
        # 1. Analyze session completion vs target duration
        completed = [s for s in recent_sessions if s.status == "completed"]
        abandoned = [s for s in recent_sessions if s.status in ["abandoned", "paused"]]
        
        if len(abandoned) >= 2 and len(completed) > 0:
            avg_abandoned_target = sum(s.target_duration_minutes for s in abandoned) / len(abandoned)
            avg_completed_duration = sum(s.actual_duration_seconds for s in completed) / len(completed) / 60
            
            if avg_abandoned_target > 35 and avg_completed_duration < 30:
                recommendations.append({
                    "recommendation_type": "session_length",
                    "title": "Optimize Session Duration",
                    "message": f"Historical data indicates you consistently sustain deep focus for ~{int(avg_completed_duration)} minutes. Trying 25-minute Pomodoro sprints may improve completion rates.",
                    "action_type": "adjust_duration",
                    "supporting_evidence": f"{len(abandoned)} recent sessions with targets >35m ended prematurely, while shorter sessions completed reliably."
                })

        # 2. Analyze time-of-day distraction frequency
        hour_distractions = defaultdict(int)
        hour_sessions = defaultdict(int)
        for s in recent_sessions:
            hr = s.started_at.hour
            hour_sessions[hr] += 1
            hour_distractions[hr] += len(s.distraction_events)

        evening_distractions = sum(hour_distractions[h] for h in range(18, 24))
        evening_sessions = sum(hour_sessions[h] for h in range(18, 24))
        if evening_sessions >= 2 and (evening_distractions / evening_sessions) >= 3.0:
            recommendations.append({
                "recommendation_type": "time_of_day",
                "title": "Evening Distraction Pattern",
                "message": "You encounter higher application switching and notification alerts during evening study sessions. Would you like to enable Deep Focus Mode after 6:00 PM?",
                "action_type": "deep_focus",
                "supporting_evidence": f"Average of {round(evening_distractions / evening_sessions, 1)} distraction indicators per evening session."
            })

        # Persist new recommendations into database
        saved = []
        for rec in recommendations:
            existing = CoachRecommendation.query.filter_by(
                user_id=user_id,
                recommendation_type=rec["recommendation_type"],
                is_dismissed=False
            ).first()
            if not existing:
                r_obj = CoachRecommendation(
                    user_id=user_id,
                    recommendation_type=rec["recommendation_type"],
                    title=rec["title"],
                    message=rec["message"],
                    action_type=rec["action_type"],
                    supporting_evidence=rec["supporting_evidence"]
                )
                db.session.add(r_obj)
                saved.append(r_obj)
                
        if saved:
            db.session.commit()
            
        return CoachRecommendation.query.filter_by(user_id=user_id, is_dismissed=False).all()
