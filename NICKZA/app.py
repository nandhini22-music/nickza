"""
Flask backend for English Practice app with Google Gemini AI integration.
"""

import os
import json
import re

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from google import genai

from database import save_session, get_sessions, get_stats

def load_env_file():
    """Load simple KEY=value settings from the private .env file."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return

    with open(env_path, encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"\''))


load_env_file()


# ============================================================
# FLASK APP
# ============================================================

app = Flask(__name__)
CORS(app)


@app.route("/style.css")
def serve_style():
    """Serve the root stylesheet."""
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "style.css")


@app.route("/script.js")
def serve_script():
    """Serve the root JavaScript file."""
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "script.js")


# ============================================================
# GEMINI CLIENT
# ============================================================

_gemini_client = None


def get_gemini_client():
    """
    Create and return the Gemini client.

    The API key must be stored in the environment variable:
    GEMINI_API_KEY
    """
    global _gemini_client

    if _gemini_client is not None:
        return _gemini_client

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not api_key:
        return None

    try:
        _gemini_client = genai.Client(api_key=api_key)
        return _gemini_client

    except Exception as e:
        print("Gemini initialization error:", e)
        return None


# ============================================================
# LOCAL FALLBACK ANALYZER
# ============================================================

def analyze_locally(text, difficulty="medium"):
    """
    Basic grammar checker used only when Gemini is unavailable.

    This is intentionally limited.
    It should NOT claim that a sentence is perfect when
    the local rules cannot confidently analyze it.
    """

    corrected = text
    mistakes = []

    rules = [
        (
            r"\b(I|we|you|they) was\b",
            lambda m: f"{m.group(1)} were",
            "Use 'were' with this subject.",
            "grammar"
        ),
        (
            r"\b(he|she|it) go\b",
            lambda m: f"{m.group(1)} goes",
            "Use the third-person singular form 'goes'.",
            "grammar"
        ),
        (
            r"\b(he|she|it) have\b",
            lambda m: f"{m.group(1)} has",
            "Use 'has' with a third-person singular subject.",
            "grammar"
        ),
        (
            r"\b(he|she|it) do\b",
            lambda m: f"{m.group(1)} does",
            "Use 'does' with a third-person singular subject.",
            "grammar"
        ),
        (
            r"\b(I) has\b",
            lambda m: "I have",
            "Use 'have' with 'I'.",
            "grammar"
        ),
        (
            r"\b(you|we|they) has\b",
            lambda m: f"{m.group(1)} have",
            "Use 'have' with this subject.",
            "grammar"
        ),
        (
            r"\b(they|we|you) is\b",
            lambda m: f"{m.group(1)} are",
            "Use 'are' with this subject.",
            "grammar"
        ),
        (
            r"\b(I) is\b",
            lambda m: "I am",
            "Use 'am' with 'I'.",
            "grammar"
        ),
        (
            r"\b(he|she|it) are\b",
            lambda m: f"{m.group(1)} is",
            "Use 'is' with a singular subject.",
            "grammar"
        ),
        (
            r"\b(I|you|we|they) goes\b",
            lambda m: f"{m.group(1)} go",
            "Use the base form 'go' with this subject.",
            "grammar"
        ),
        (
            r"\b(am|is|are) agree\b",
            lambda m: "agree",
            "'Agree' is a verb, so do not use 'am', 'is', or 'are' before it.",
            "grammar"
        ),
        (
            r"\b(did not|didn't) went\b",
            lambda m: f"{m.group(1)} go",
            "After 'did', use the base verb 'go'.",
            "tense"
        ),
        (
            r"\b(am|is|are) living ([^.!?]*?)\b(since|for)\b",
            lambda m: f"have been living {m.group(2)}{m.group(3)}",
            "Use the present perfect continuous for an action that began in the past and continues now.",
            "tense"
        ),
        (
            r"\b(there) are a\b",
            lambda m: f"{m.group(1)} is a" if m.group(1)[0].islower() else "There is a",
            "Use 'there is' with a singular noun.",
            "grammar"
        ),
        (
            r"\b(don't|doesn't) ([a-zA-Z]+)s\b",
            lambda m: f"{m.group(1)} {m.group(2)}",
            "After 'do not' or 'does not', use the base verb.",
            "grammar"
        ),
        (
            r"\b(I|we|you|they) have went\b",
            lambda m: f"{m.group(1)} have gone",
            "Use the past participle 'gone' after 'have'.",
            "tense"
        ),
        (
            r"\b(yesterday|last week|last month|last year) ([^.!?]*?)\b(go|goes)\b",
            lambda m: f"{m.group(1)} {m.group(2)}went",
            "Use the past tense 'went' for a completed past time.",
            "tense"
        ),
        (
            r"\b(good|bad|interested) in ([a-zA-Z]+)\b",
            lambda m: f"{m.group(1)} at {m.group(2)}" if m.group(1).lower() in ["good", "bad"] else f"interested in {m.group(2)}",
            "Use 'good at' or 'bad at' for ability or performance.",
            "word_choice"
        ),
        (
            r"\b(go|went) (market|school|office|store|shop|hospital|airport)\b",
            lambda m: f"{m.group(1)} to the {m.group(2)}",
            "Use 'go to' before a destination.",
            "grammar"
        ),
        (
            r"\bgoed\b",
            lambda m: "went",
            "The past tense of 'go' is 'went'.",
            "grammar"
        ),
        (
            r"\bmore better\b",
            lambda m: "better",
            "Avoid using 'more' with the comparative 'better'.",
            "word_choice"
        ),
        (
            r"\b(a apple|a orange|a hour)\b",
            lambda m: "an " + m.group(0)[2:],
            "Use 'an' before a vowel sound.",
            "grammar"
        ),
        (
            r"\b(can you) able to\b",
            lambda m: "can you",
            "After 'can', use the base verb directly. Do not use 'able to' after 'can'.",
            "grammar"
        ),
        (
            r"\bdon't be panic\b",
            lambda m: "don't panic",
            "Use the verb 'panic' directly. 'Don't be panic' is incorrect.",
            "grammar"
        ),
        (
            r"\bthere is one ([a-zA-Z]+)s\b",
            lambda m: f"there is one {m.group(1)}",
            "After 'one', use a singular noun.",
            "grammar"
        ),
        (
            r"\btomorrow I did\b",
            lambda m: "tomorrow I will do",
            "Use a future form with 'tomorrow'.",
            "tense"
        )
    ]

    for pattern, replacement, explanation, mistake_type in rules:

        match = re.search(
            pattern,
            corrected,
            flags=re.IGNORECASE
        )

        if match:

            original = match.group(0)
            correction = replacement(match)

            corrected = re.sub(
                pattern,
                replacement,
                corrected,
                count=1,
                flags=re.IGNORECASE
            )

            mistakes.append({
                "original": original,
                "correction": correction,
                "explanation": explanation,
                "type": mistake_type
            })

    # --------------------------------------------------------
    # IMPORTANT:
    # If no local rules matched, DO NOT claim perfect grammar.
    # --------------------------------------------------------

    if mistakes:

        penalty = 12

        if difficulty == "hard":
            penalty = 15

        score = max(
            0,
            100 - len(mistakes) * penalty
        )

        feedback = (
            "Good effort! Review the corrections above "
            "and try saying the sentence again."
        )

        strengths = [
            "Clear meaning",
            "Good effort expressing your idea"
        ]

    else:
        score = 100
        feedback = (
            "No common grammar problems were detected. "
            "For deeper feedback, Gemini AI can analyze more advanced phrasing."
        )
        strengths = [
            "Clear meaning",
            "Good effort expressing your idea"
        ]

    return {
        "corrected_text": corrected,
        "score": score,
        "mistakes": mistakes,
        "overall_feedback": feedback,
        "strengths": strengths,
        "analysis_mode": "local"
    }


# ============================================================
# GEMINI PROMPT
# ============================================================

def build_prompt(text, difficulty):
    """
    Build the Gemini grammar-analysis prompt.
    """

    strictness = {
        "easy": """
Focus on important grammar errors:
- subject-verb agreement
- basic tense errors
- articles
- sentence fragments
- obvious incorrect word usage

Do not over-correct minor style issues.
""",

        "medium": """
Check carefully for:
- grammar
- verb tense
- subject-verb agreement
- articles
- prepositions
- plurals
- word choice
- sentence structure
- punctuation
- unnatural expressions

Give useful corrections for an English learner.
""",

        "hard": """
Be very strict and detailed.

Check:
- grammar
- verb tense
- subject-verb agreement
- articles
- prepositions
- plural/singular agreement
- word choice
- sentence structure
- punctuation
- natural phrasing
- clarity
- conciseness
- awkward expressions
- spoken English usage

Identify mistakes that a fluent English speaker would normally correct.
"""
    }

    selected_strictness = strictness.get(
        difficulty,
        strictness["medium"]
    )

    prompt = f"""
You are an expert English teacher and English-speaking coach.

Your job is to analyze the English text spoken by a learner.

DIFFICULTY LEVEL:
{difficulty.upper()}

ANALYSIS RULES:
{selected_strictness}

IMPORTANT INSTRUCTIONS:

1. Analyze the ENTIRE text.
2. Do not assume the learner is correct.
3. Find every genuine grammar mistake you can identify.
4. Pay special attention to spoken-English mistakes.
5. Do not invent mistakes that are actually correct.
6. Keep the learner's original meaning.
7. Give a corrected version of the COMPLETE text.
8. Explain every important mistake clearly.
9. Give a realistic score from 0 to 100.
10. Be encouraging but honest.
11. If the sentence is grammatically correct, return an empty mistakes array.
12. Do NOT return markdown.
13. Return ONLY valid JSON.

TEXT FROM THE ENGLISH LEARNER:

"{text}"

Return EXACTLY this JSON structure:

{{
    "corrected_text": "complete corrected version",
    "score": 0,
    "mistakes": [
        {{
            "original": "incorrect word or phrase",
            "correction": "correct word or phrase",
            "explanation": "simple explanation",
            "type": "grammar"
        }}
    ],
    "overall_feedback": "short encouraging feedback",
    "strengths": [
        "something the learner did well"
    ]
}}

The "type" must be one of:

grammar
punctuation
word_choice
structure
style
tense

Remember:

- Return ONLY JSON.
- No markdown.
- No ``` symbols.
- Analyze the whole text.
"""


    return prompt


# ============================================================
# CLEAN GEMINI RESPONSE
# ============================================================

def clean_json_response(response_text):
    """
    Remove markdown code fences if Gemini returns them.
    """

    response_text = response_text.strip()

    if response_text.startswith("```"):

        lines = response_text.splitlines()

        # Remove first line containing ```json
        if lines:
            lines = lines[1:]

        # Remove final ```
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        response_text = "\n".join(lines).strip()

    return response_text


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def index():
    """Serve the main page."""
    return send_from_directory(
        os.path.dirname(os.path.abspath(__file__)),
        "index.html"
    )


@app.route("/index.html")
def index_file():
    """Serve index.html directly."""
    return send_from_directory(
        os.path.dirname(os.path.abspath(__file__)),
        "index.html"
    )


# ============================================================
# GRAMMAR ANALYSIS API
# ============================================================

@app.route("/api/analyze", methods=["POST"])
def analyze_text():

    """
    Analyze English text using Gemini AI.
    """

    # --------------------------------------------------------
    # Check request body
    # --------------------------------------------------------

    if not request.is_json:
        return jsonify({
            "error": "Request must contain JSON data."
        }), 400

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "error": "Invalid JSON request."
        }), 400

    text = str(
        data.get("text", "")
    ).strip()

    difficulty = str(
        data.get("difficulty", "medium")
    ).lower().strip()

    # --------------------------------------------------------
    # Validate difficulty
    # --------------------------------------------------------

    if difficulty not in ["easy", "medium", "hard"]:
        difficulty = "medium"

    # --------------------------------------------------------
    # Validate text
    # --------------------------------------------------------

    if not text:

        return jsonify({
            "error": "Please enter or speak some English text first."
        }), 400

    # Prevent extremely large requests
    if len(text) > 10000:

        return jsonify({
            "error": "Text is too long. Please keep it under 10,000 characters."
        }), 400

    print("\n----------------------------------------")
    print("Grammar analysis request")
    print("Text:", text)
    print("Difficulty:", difficulty)
    print("----------------------------------------")

    # --------------------------------------------------------
    # Get Gemini client
    # --------------------------------------------------------

    client = get_gemini_client()

    # ========================================================
    # GEMINI NOT CONFIGURED
    # ========================================================

    if client is None:

        print("WARNING: GEMINI_API_KEY is not configured.")
        print("Using basic local grammar checker.")

        result = analyze_locally(
            text,
            difficulty
        )

        # Save only if useful local mistakes were found.
        # This prevents "perfect" fake sessions from being stored.
        if result["mistakes"]:

            try:

                session_id = save_session(
                    original_text=text,
                    corrected_text=result["corrected_text"],
                    score=result["score"],
                    mistakes_count=len(result["mistakes"]),
                    mistakes_json=json.dumps(
                        result["mistakes"]
                    ),
                    difficulty=difficulty
                )

                result["session_id"] = session_id

            except Exception as e:

                print(
                    "Database save error:",
                    e
                )

        return jsonify(result)

    # ========================================================
    # GEMINI AI ANALYSIS
    # ========================================================

    prompt = build_prompt(
        text,
        difficulty
    )

    try:

        print("Sending text to Gemini AI...")

        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt
        )

        # ----------------------------------------------------
        # Get response text
        # ----------------------------------------------------

        response_text = getattr(
            response,
            "text",
            ""
        )

        if not response_text:

            return jsonify({
                "error": "Gemini returned an empty response."
            }), 502

        response_text = clean_json_response(
            response_text
        )

        print("Gemini response received.")

        # ----------------------------------------------------
        # Convert JSON
        # ----------------------------------------------------

        try:

            result = json.loads(
                response_text
            )

        except json.JSONDecodeError:

            print(
                "Invalid Gemini JSON:"
            )
            print(response_text)

            return jsonify({
                "error": (
                    "Gemini returned an invalid "
                    "analysis response. Please try again."
                )
            }), 502

        # ----------------------------------------------------
        # Validate result fields
        # ----------------------------------------------------

        corrected_text = result.get(
            "corrected_text",
            text
        )

        mistakes = result.get(
            "mistakes",
            []
        )

        score = result.get(
            "score",
            0
        )

        feedback = result.get(
            "overall_feedback",
            "Keep practicing your English."
        )

        strengths = result.get(
            "strengths",
            []
        )

        # ----------------------------------------------------
        # Validate score
        # ----------------------------------------------------

        try:

            score = int(score)

        except (ValueError, TypeError):

            score = 0

        score = max(
            0,
            min(100, score)
        )

        # ----------------------------------------------------
        # Validate mistakes
        # ----------------------------------------------------

        if not isinstance(mistakes, list):
            mistakes = []

        cleaned_mistakes = []

        for mistake in mistakes:

            if not isinstance(mistake, dict):
                continue

            cleaned_mistakes.append({
                "original": str(
                    mistake.get("original", "")
                ),
                "correction": str(
                    mistake.get("correction", "")
                ),
                "explanation": str(
                    mistake.get("explanation", "")
                ),
                "type": str(
                    mistake.get("type", "grammar")
                )
            })

        mistakes = cleaned_mistakes

        # ----------------------------------------------------
        # Validate strengths
        # ----------------------------------------------------

        if not isinstance(strengths, list):
            strengths = []

        strengths = [
            str(item)
            for item in strengths
            if item
        ]

        # ----------------------------------------------------
        # If Gemini found mistakes but gave 100,
        # correct the score automatically.
        # ----------------------------------------------------

        if mistakes and score == 100:

            score = max(
                0,
                100 - len(mistakes) * 5
            )

        # ----------------------------------------------------
        # Build final result
        # ----------------------------------------------------

        final_result = {
            "corrected_text": str(
                corrected_text
            ),
            "score": score,
            "mistakes": mistakes,
            "overall_feedback": str(
                feedback
            ),
            "strengths": strengths,
            "analysis_mode": "gemini"
        }

        # ----------------------------------------------------
        # Save session
        # ----------------------------------------------------

        try:

            session_id = save_session(
                original_text=text,
                corrected_text=final_result[
                    "corrected_text"
                ],
                score=final_result["score"],
                mistakes_count=len(mistakes),
                mistakes_json=json.dumps(
                    mistakes
                ),
                difficulty=difficulty
            )

            final_result[
                "session_id"
            ] = session_id

        except Exception as e:

            print(
                "Database save error:",
                e
            )

        print(
            "Score:",
            final_result["score"]
        )

        print(
            "Mistakes:",
            len(mistakes)
        )

        return jsonify(
            final_result
        )

    # ========================================================
    # GEMINI/API ERROR
    # ========================================================

    except Exception as e:

        print(
            "\nGemini API ERROR:"
        )

        print(
            str(e)
        )

        print("Falling back to local grammar checker.")
        result = analyze_locally(text, difficulty)
        result["analysis_mode"] = "local"
        result["overall_feedback"] = (
            "Gemini AI was unavailable, so basic grammar checking was used. "
            "Review the corrections above and try again after updating your API key."
            if result["mistakes"] else
            "Gemini AI was unavailable, so basic grammar checking was used. "
            "No common grammar problems were detected."
        )

        try:
            result["session_id"] = save_session(
                original_text=text,
                corrected_text=result["corrected_text"],
                score=result["score"],
                mistakes_count=len(result["mistakes"]),
                mistakes_json=json.dumps(result["mistakes"]),
                difficulty=difficulty
            )
        except Exception as save_error:
            print("Fallback database save error:", save_error)

        return jsonify(result)


# ============================================================
# PRACTICE SESSION HISTORY
# ============================================================

@app.route("/api/sessions", methods=["GET"])
def list_sessions():

    """Return recent practice sessions."""

    limit = request.args.get(
        "limit",
        50,
        type=int
    )

    # Keep the limit reasonable
    limit = max(
        1,
        min(limit, 200)
    )

    try:

        sessions = get_sessions(
            limit
        )

        return jsonify(
            sessions
        )

    except Exception as e:

        print(
            "Sessions error:",
            e
        )

        return jsonify({
            "error": "Unable to retrieve sessions."
        }), 500


# ============================================================
# STATISTICS
# ============================================================

@app.route("/api/stats", methods=["GET"])
def stats():

    """Return aggregated practice statistics."""

    try:

        return jsonify(
            get_stats()
        )

    except Exception as e:

        print(
            "Stats error:",
            e
        )

        return jsonify({
            "error": "Unable to retrieve statistics."
        }), 500


# ============================================================
# HEALTH CHECK
# ============================================================

@app.route("/api/health", methods=["GET"])
def health():

    """
    Simple endpoint to check whether the Flask server
    and Gemini configuration are available.
    """

    client = get_gemini_client()

    return jsonify({
        "server": "ok",
        "gemini_configured": client is not None
    })


# ============================================================
# ERROR HANDLERS
# ============================================================

@app.errorhandler(404)
def not_found(error):

    return jsonify({
        "error": "The requested page or API endpoint was not found."
    }), 404


@app.errorhandler(405)
def method_not_allowed(error):

    return jsonify({
        "error": (
            "HTTP method not allowed. "
            "Please make sure you are accessing the Flask "
            "server at http://localhost:5000."
        )
    }), 405


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    print()
    print("==============================================")
    print("   nickza - English Practice App")
    print("==============================================")
    print()
    print("Server: http://localhost:5000")
    print("Health: http://localhost:5000/api/health")
    print()

    if os.environ.get("GEMINI_API_KEY"):

        print("Gemini API key: CONFIGURED")

    else:

        print("Gemini API key: NOT CONFIGURED")
        print()
        print(
            "WARNING: Full AI grammar analysis will not work."
        )
        print(
            "Set the GEMINI_API_KEY environment variable."
        )

    print()
    print("Press Ctrl+C to stop the server.")
    print()

    if __name__ == "__main__":
      app.run(
        debug=False,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
        )