"""
FocusLearn AI - Intelligent Study Planner Service
Generates structured study schedules with learning, practice, and revision intervals.
"""
import math
import datetime

class StudyPlannerService:
    @staticmethod
    def generate_plan(subject_id, title, chapters_or_topics, difficulty="medium", available_hours=2.0, target_date=None, include_revision=True):
        """
        Generates an actionable multi-day study schedule.
        """
        if not chapters_or_topics:
            chapters_or_topics = ["Introduction & Fundamentals", "Core Concepts", "Advanced Applications", "Comprehensive Review"]
            
        if isinstance(chapters_or_topics, str):
            topics = [t.strip() for t in chapters_or_topics.split("\n") if t.strip()]
        else:
            topics = list(chapters_or_topics)

        # Multipliers based on difficulty
        diff_weights = {
            "easy": 1.0,
            "medium": 1.35,
            "hard": 1.8
        }
        weight = diff_weights.get(difficulty.lower(), 1.35)

        today = datetime.date.today()
        if target_date:
            if isinstance(target_date, str):
                target_dt = datetime.date.fromisoformat(target_date.split("T")[0])
            else:
                target_dt = target_date
            total_days = max(1, (target_dt - today).days)
        else:
            total_days = max(len(topics) * 2, 7)
            target_dt = today + datetime.timedelta(days=total_days)

        tasks = []
        order_idx = 1
        day_offset = 0

        # Step 1: Assign learning tasks for each topic
        for idx, topic in enumerate(topics):
            # Learn task
            duration_learn = int(round(45 * weight))
            tasks.append({
                "chapter_or_topic": topic,
                "task_type": "learn",
                "scheduled_date": today + datetime.timedelta(days=min(day_offset, total_days - 1)),
                "duration_minutes": duration_learn,
                "order_index": order_idx
            })
            order_idx += 1

            # Practice task
            duration_practice = int(round(30 * weight))
            tasks.append({
                "chapter_or_topic": f"Practice: {topic}",
                "task_type": "practice",
                "scheduled_date": today + datetime.timedelta(days=min(day_offset + 1, total_days - 1)),
                "duration_minutes": duration_practice,
                "order_index": order_idx
            })
            order_idx += 1
            day_offset += 1

        # Step 2: Add spaced revision checkpoints if requested
        if include_revision:
            revision_day = max(day_offset, int(total_days * 0.75))
            tasks.append({
                "chapter_or_topic": f"Comprehensive Revision: {title}",
                "task_type": "revision",
                "scheduled_date": today + datetime.timedelta(days=min(revision_day, total_days - 1)),
                "duration_minutes": 60,
                "order_index": order_idx
            })
            order_idx += 1
            
            tasks.append({
                "chapter_or_topic": f"Final Practice & Assessment",
                "task_type": "mock_test",
                "scheduled_date": target_dt,
                "duration_minutes": 50,
                "order_index": order_idx
            })

        return {
            "title": title,
            "difficulty": difficulty,
            "target_date": target_dt,
            "available_hours_per_day": available_hours,
            "generated_tasks": tasks
        }
