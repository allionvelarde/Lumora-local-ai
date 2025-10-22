# ai_logic.py
import random

def generate_tailored_lesson(text: str, mi_type: str) -> str:
    """
    Simple local "tailoring" logic. Replace with your own LLM call later.
    Produces structured lesson: short intro, 3 key points, 2 practice questions.
    """
    mi = (mi_type or "General").strip()
    intro_map = {
        "Linguistic": "Use reading and writing strategies to explore this topic.",
        "Logical-Mathematical": "Focus on logic, steps, and problem-solving.",
        "Visual-Spatial": "Use diagrams, charts, and imagery to visualize the topic.",
        "Bodily-Kinesthetic": "Use hands-on activities and movement to learn.",
        "Musical": "Use rhythm, jingles, or melodies to remember concepts.",
        "Interpersonal": "Use group activities, discussions and role-play.",
        "Intrapersonal": "Reflect and relate the topic to personal experiences."
    }

    intro = intro_map.get(mi, intro_map["Linguistic"] if "ling" in mi.lower() else "Approach the topic with a variety of strategies.")

    # keep text trim
    body = (text or "No content provided.").strip()
    # create 3 key points — naive split by sentences or by chunks
    sentences = [s.strip() for s in body.replace("\n", " ").split(".") if s.strip()]
    key_points = []
    if len(sentences) >= 3:
        key_points = sentences[:3]
    else:
        # break text into chunks of ~70 chars
        for i in range(0, len(body), 70):
            key_points.append(body[i:i+70].strip())
        key_points = [kp for kp in key_points if kp][:3]

    while len(key_points) < 3:
        key_points.append("Practice this idea further by exploring examples.")

    practice_qs = [
        f"Explain in your own words: {key_points[0][:80]}?",
        f"Create an example or problem related to: {key_points[1][:80]}?"
    ]

    # small variation
    if "mus" in mi.lower():
        practice_qs = [
            f"Write a short song or rhyme to remember: {key_points[0][:50]}",
            f"Create a rhythm or beat to recall: {key_points[1][:50]}"
        ]

    result = []
    result.append(f"Tailored for: {mi}")
    result.append("")
    result.append(f"Intro: {intro}")
    result.append("")
    result.append("Key points:")
    for idx, kp in enumerate(key_points, start=1):
        result.append(f"{idx}. {kp}")
    result.append("")
    result.append("Practice questions:")
    for i, q in enumerate(practice_qs, start=1):
        result.append(f"{i}. {q}")

    return "\n".join(result)
