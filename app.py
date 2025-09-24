from flask import Flask, render_template, request, jsonify
import google.generativeai as genai
import os
from dotenv import load_dotenv
import re
import random
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Configure Gemini API
gemini_api_key = os.getenv("GEMINI_API_KEY")
if not gemini_api_key:
    logging.error("Gemini API key not found in environment variables")
    raise ValueError("GEMINI_API_KEY is not set in .env file")

genai.configure(api_key=gemini_api_key)

# Mock trending topics
TRENDING_TOPICS = ["#AIRevolution", "#TechTrends", "#MotivationMonday", "#TravelVibes", "#FitnessGoals", "#FoodieLife"]

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

@app.route("/generate", methods=["POST"])
def generate():
    try:
        data = request.get_json()
        topic = data.get("topic", "").strip()
        style = data.get("style", "General").strip()
        tone = data.get("tone", "Casual").strip()
        language = data.get("language", "English").strip()
        temperature = float(data.get("temperature", 0.8))
        max_chars = int(data.get("max_chars", 1000))

        logging.debug(f"Received request: topic={topic}, style={style}, tone={tone}, language={language}, temperature={temperature}, max_chars={max_chars}")

        if not topic:
            logging.warning("Topic is empty")
            return jsonify({"error": "Topic cannot be empty"}), 400
        if max_chars < 50 or max_chars > 2200:
            logging.warning(f"Invalid max_chars: {max_chars}")
            return jsonify({"error": "Max characters must be between 50 and 2200"}), 400
        if temperature < 0.5 or temperature > 1.5:
            logging.warning(f"Invalid temperature: {temperature}")
            return jsonify({"error": "Creativity must be between 0.5 and 1.5"}), 400

        style_prompts = {
            "Funny": "Generate a humorous and witty social media caption.",
            "Motivational": "Generate an inspiring and uplifting social media caption.",
            "Promotional": "Generate an engaging and sales-driven marketing caption.",
            "General": "Generate a catchy and engaging social media caption."
        }
        tone_prompts = {
            "Formal": "Use a professional and polished tone.",
            "Casual": "Use a relaxed and friendly tone.",
            "Witty": "Use a clever and sharp tone.",
            "Emotional": "Use a heartfelt and touching tone.",
            "Sarcastic": "Use a sarcastic and edgy tone."
        }
        
        system_prompt = f"{style_prompts.get(style, style_prompts['General'])} {tone_prompts.get(tone, tone_prompts['Casual'])} Write in {language}. Include 2-3 relevant hashtags and 1-2 emojis. Ensure the caption is complete, self-contained, and under {max_chars} characters, including hashtags and emojis."

        user_prompt = f"Write exactly one complete, engaging caption about: {topic}. The caption must be under {max_chars} characters, including hashtags and emojis. Follow it with a short version (up to 50% of {max_chars} characters) on a new line, separated by a pipe (|). Do not use dashes or other markers."

        # Try different Gemini models
        try:
            # First try gemini-1.5-flash (newer model)
            model = genai.GenerativeModel('gemini-1.5-flash')
        except:
            try:
                # Fallback to gemini-1.0-pro
                model = genai.GenerativeModel('gemini-1.0-pro')
            except:
                # Last fallback to older model
                model = genai.GenerativeModel('models/text-bison-001')
        
        # Configure generation parameters
        generation_config = genai.types.GenerationConfig(
            temperature=temperature,
            max_output_tokens=500,
            top_p=0.8,
            top_k=40
        )

        # Generate content
        response = model.generate_content(
            f"{system_prompt}\n\n{user_prompt}",
            generation_config=generation_config
        )

        caption_text = response.text.strip()
        logging.debug(f"Gemini response: {caption_text}")

        if not caption_text or len(caption_text) < 20:
            logging.error(f"Invalid caption response: {caption_text}")
            return jsonify({"error": "Failed to generate a valid caption"}), 500

        # Handle different response formats
        if "|" in caption_text:
            parts = caption_text.split("|", 1)
            full_caption = parts[0].strip()
            short_caption = parts[1].strip()
        else:
            # If no pipe separator, create short version manually
            full_caption = caption_text
            short_caption = caption_text[:max_chars//2].rsplit(" ", 1)[0] + "..." if len(caption_text) > max_chars//2 else caption_text

        if len(full_caption) > max_chars:
            full_caption = full_caption[:max_chars].rsplit(" ", 1)[0] + "..."
        if len(short_caption) > max_chars//2:
            short_caption = short_caption[:max_chars//2].rsplit(" ", 1)[0] + "..."

        hashtags = re.findall(r'#\w+', full_caption)
        emojis = re.findall(r'[\U0001F300-\U0001F9FF]', full_caption)

        engagement_score = min(100, len(full_caption) // 3 + len(hashtags) * 10 + len(emojis) * 5)
        engagement = "High" if engagement_score > 70 else "Medium" if engagement_score > 40 else "Low"

        readability = min(100, 90 - len(full_caption) // 10)
        creativity = int(temperature * 100)
        engagement_potential = engagement_score
        feedback = {
            "readability": readability,
            "creativity": creativity,
            "engagement": engagement_potential,
            "comment": f"Readability: {readability}/100, Creativity: {creativity}/100, Engagement: {engagement_potential}/100"
        }

        caption_with_info = {
            "text": full_caption,
            "short_text": short_caption,
            "char_count": len(full_caption),
            "hashtags": hashtags,
            "emojis": emojis,
            "engagement": engagement,
            "feedback": feedback
        }

        trending_suggestions = random.sample(TRENDING_TOPICS, min(3, len(TRENDING_TOPICS)))

        logging.debug(f"Generated caption: {caption_with_info}")
        return jsonify({
            "captions": [caption_with_info],
            "trending_suggestions": trending_suggestions
        })

    except Exception as e:
        logging.error(f"Gemini API error: {str(e)}")
        return jsonify({"error": f"AI service error: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(debug=True)