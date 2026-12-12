# CIS 117 Final Project - AI Coding Practice Coach
# Maksim Lukoianov
# Checks AI-generated quiz questions and calculates quiz scores.
"""Quiz checking and scoring, separate from the GUI."""


def validate_questions(questions: list) -> list:
    """Check that Gemini returned five usable multiple-choice questions."""
    if not isinstance(questions, list) or len(questions) != 5:
        raise ValueError("The quiz must contain exactly five questions.")

    for number, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            raise ValueError(f"Question {number} is not a dictionary.")

        text = question.get("question")
        options = question.get("options")
        answer = question.get("correct_index")
        explanation = question.get("explanation")

        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Question {number} is missing its text.")
        if not isinstance(options, list) or len(options) != 4:
            raise ValueError(f"Question {number} needs four options.")
        if not all(isinstance(option, str) and option.strip() for option in options):
            raise ValueError(f"Question {number} has an empty option.")
        if len({option.strip().lower() for option in options}) != 4:
            raise ValueError(f"Question {number} has repeated options.")
        if type(answer) is not int or answer not in range(4):
            raise ValueError(f"Question {number} has an invalid correct answer.")
        if not isinstance(explanation, str) or not explanation.strip():
            raise ValueError(f"Question {number} needs an explanation.")

    return questions


def grade_quiz(questions: list, answers: list) -> dict:
    """Compare the user's answers with the answer key and return feedback."""
    if not questions or len(questions) != len(answers):
        raise ValueError("Each question needs an answer entry.")

    score: int = 0
    reviews: list = []

    for question, answer in zip(questions, answers):
        if type(answer) is not int or answer not in range(-1, 4):
            raise ValueError("An answer must be -1, 0, 1, 2, or 3.")

        correct = answer == question["correct_index"]
        if correct:
            score += 1

        reviews.append({
            "question": question["question"],
            "options": question["options"],
            "selected_index": answer,
            "correct_index": question["correct_index"],
            "is_correct": correct,
            "explanation": question["explanation"],
        })

    return {"score": score, "total": len(questions), "reviews": reviews}
