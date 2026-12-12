# CIS 117 Final Project - AI Coding Practice Coach
# Maksim Lukoianov
# Connects to Gemini and generates Python lessons and quizzes.
"""Handle Gemini API requests without putting API code in the GUI."""

import json
import os
import time

# Try the less expensive model first, then a second supported model.
# These are internal choices; the user does not have to select a model.
MODELS: list = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


class AIServiceError(Exception):
    """An error that can be displayed in the application."""


def load_api_key() -> str:
    """Read the private key from the environment or the project's .env file."""
    key: str = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key

    filename: str = os.path.join(os.path.dirname(__file__), ".env")
    try:
        with open(filename, "r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"\'')
    except FileNotFoundError:
        pass

    return ""


class GeminiService:
    """Generate lessons and quizzes through Google's Gemini API."""

    def __init__(self) -> None:
        """Create the Gemini client using the saved, private API key."""
        key: str = load_api_key()
        if not key:
            raise AIServiceError(
                "Gemini API key not found. Create a .env file with "
                "GEMINI_API_KEY=your_key and restart the app."
            )

        try:
            from google import genai
            self.client = genai.Client(api_key=key)
        except Exception as error:
            raise AIServiceError(
                "Could not start Gemini. Make sure you ran 'uv sync'."
            ) from error

    def _generate(self, prompt: str, json_response: bool = False) -> str:
        """Try Gemini models automatically and retry temporary server errors."""
        config = {"response_mime_type": "application/json"} if json_response else None

        for model in MODELS:
            for attempt in range(2):
                try:
                    response = self.client.models.generate_content(
                        model=model, contents=prompt, config=config
                    )
                    text: str = response.text or ""
                    if not text.strip():
                        raise AIServiceError("Gemini returned an empty response.")
                    return text.strip()

                except AIServiceError:
                    raise
                except Exception as error:
                    code = getattr(error, "code", None)

                    # A bad API key or missing permission will not be fixed
                    # by requesting the same content from another model.
                    if code in (401, 403):
                        raise AIServiceError(
                            "Gemini rejected the API key or access permissions."
                        ) from error

                    # Overloaded or rate-limited models may work after a retry.
                    if code in (429, 500, 502, 503, 504):
                        if attempt == 0:
                            time.sleep(2)
                            continue
                        break  # Move to the next model.

                    # If this model is unavailable, try the next model.
                    if code in (400, 404):
                        break

                    raise AIServiceError(f"Gemini request failed: {error}") from error

        raise AIServiceError(
            "Gemini is unavailable right now. Both models were tried. "
            "Please try again later."
        )

    def generate_lesson(self, topic: str, difficulty: str) -> str:
        """Ask Gemini to explain a Python topic and provide a code example."""
        prompt: str = (
            "You are a tutor teaching an introductory college Python course. "
            f"Explain {topic} at the {difficulty.lower()} level, using only "
            "concepts suitable for a first Python programming class. "
            "Focus on the chosen topic and do not introduce advanced topics "
            "such as closures, decorators, higher-order functions, or function "
            "factories unless the user specifically chose that topic. "
            "Explain why the concept matters, and give one short, runnable "
            "Python example followed by an easy, line-by-line walkthrough. "
            "Basic type annotations such as 'name: str = \"Alex\"' and "
            "'def add(a: int, b: int) -> int:' are fine, but do NOT import "
            "anything from the typing module or use Callable, TypedDict, "
            "Optional, Union, or advanced type syntax. "
            "Use only the standard Python library. End with two key takeaways. "
            "Keep the lesson around 250 words. Do not write quiz questions yet."
        )
        return self._generate(prompt)

    def generate_quiz(self, topic: str, difficulty: str, lesson: str) -> list:
        """Ask Gemini for five quiz questions and validate the returned JSON."""
        from quiz import validate_questions

        prompt: str = (
            f"Create exactly FIVE {difficulty.lower()}-level multiple-choice "
            f"questions testing the following Python lesson about {topic}. "
            "Return a JSON object with a 'questions' list. "
            "Each question must have: 'question' (text), 'options' (list of "
            "exactly FOUR distinct strings), 'correct_index' (integer 0-3), "
            "and 'explanation' (short text). The correct answer must be "
            "unambiguous. Vary its position. No other fields.\n\n"
            f"LESSON:\n{lesson[:9000]}"
        )
        raw: str = self._generate(prompt, json_response=True)

        try:
            data: dict = json.loads(raw)
            return validate_questions(data["questions"])
        except (ValueError, TypeError, KeyError) as error:
            raise AIServiceError(
                "Gemini returned an invalid quiz. Please try generating it again."
            ) from error
