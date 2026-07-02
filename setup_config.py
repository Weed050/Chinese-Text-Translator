import os

ENV_FILE = ".env"

DEFAULT_ENV_CONTENT = r"""# ==================== SHARED PROJECT CONFIGURATION ====================

BOOK_NAME=My_Novel
TARGET_LANGUAGE=English

# ==================== SCRIPT 1: TEXT SEGMENTATION (SPLITTER) ====================

SOURCE_TXT_FILE=MyBook_raw_text.txt
MAX_CHARS_PER_PACKAGE=4500

# --- CHAPTER SIGNATURE / PATTERN ---
# Enter "AUTO" to let the script automatically detect the layout format.
# If you want to force a specific style, uncomment one of the below or enter your own regex:
# CHAPTER_PATTERN=(?:分卷阅读|.卷阅读|分.阅读)\s*([0-9a-zA-Z一二三四五六七八九十百千]+)
# CHAPTER_PATTERN=第\s*([0-9一二三四五六七八九十百千]+)\s*[章回卷节]

CHAPTER_PATTERN=AUTO

# ==================== SCRIPT 2: TRANSLATION & AI PROVIDERS ====================
# Priority list of AI providers (comma-separated) - determines the execution order.
# The script always starts with the FIRST provider on the left.
# If the active provider hits a Rate Limit or Quota error, the program will ask
# you via console [Y/N] to automatically switch to the NEXT backup engine.
#
# Options: DeepSeek, Gemini, Groq, OpenAI
# Example below: Uses Groq first -> and falls back to safety net - Gemini

PROVIDER_PRIORITY=Groq,Gemini

# If you have (for example) 2 Gemini keys and 1 Groq, you can write: Gemini,Gemini,Groq
#PROVIDER_PRIORITY=Groq,Gemini,Gemini

# --- API KEYS ---
# You can use MULTIPLE API KEYS by separating them with commas!
# Example: GEMINI_API_KEY=key1_here,key2_here,key3_here
DEEPSEEK_API_KEY=YOUR_DEEPSEEK_KEY_HERE
GEMINI_API_KEY=YOUR_GEMINI_KEY_HERE
GROQ_API_KEY=YOUR_GROQ_KEY_HERE
OPENAI_API_KEY=YOUR_OPENAI_KEY_HERE

# --- AI MODELS ---
# Gemini recommended: gemini-2.5-flash (default)(slow, great quality, 20 requests?/day), gemini-2.5-flash-lite, gemini-2.5-pro
# Groq Link: https://aistudio.google.com/app/api-keys
# List of models: https://ai.google.dev/gemini-api/docs/models

#MODEL_GEMINI=gemini-2.5-flash-lite
#MODEL_GEMINI=gemini-2.5-pro

MODEL_GEMINI=gemini-2.5-flash


# Groq recommended: llama-3.3-70b-versatile (very fast, not accurate in Polish)(trained in English), llama-3.1-8b-instant
# Groq Link: https://console.groq.com/keys
# Groq models list: https://console.groq.com/docs/models
GROQ_MODEL=llama-3.3-70b-versatile


# OpenAI recommended: gpt-4o-mini (cheap/fast)
# OpenAI Link: https://platform.openai.com/api-keys
OPENAI_MODEL=gpt-4o-mini

# DeepSeek recommended: deepseek-v4-flash (deepseek-chat - obsolete)
# DeepSeek Link: https://platform.deepseek.com/
DEEPSEEK_MODEL=deepseek-v4-flash

# --- TEMPERATURE SETTINGS (WARNING: Advanced users only!) ---
# 0.3 is optimal for translation. Higher values (e.g., 0.7) make the AI more creative 
# but dramatically increase the risk of it ignoring formatting or skipping text.

DEEPSEEK_TEMPERATURE=0.3
GEMINI_TEMPERATURE=0.3
GROQ_TEMPERATURE=0.3
OPENAI_TEMPERATURE=0.3

# ==================== TRANSLATION SETTINGS ====================
TARGET_INTERVAL=4.5
MERGE_CACHE_ON_FAILURE=True

# --- EXPORT FORMATS ---
EXPORT_EPUB=True
EXPORT_TXT=False

# ==================== GLOBAL CHAPTER RANGE FILTER ====================
#CHAPTER_START=12
#CHAPTER_END=14

CHAPTER_START=
CHAPTER_END=

# Set to True if you want to overwrite existing translations for the selected TARGET_LANGUAGE
# Default behavior: skip existing files
FORCE_RETRANSLATE=False
"""

def manage_env():
    if not os.path.exists(ENV_FILE):
        print(f"File {ENV_FILE} not found. Creating a new one...")
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            f.write(DEFAULT_ENV_CONTENT)
        print("[SUCCESS] New .env file has been generated!")
        return

    print(f"Found {ENV_FILE} file. Checking for missing variables...")
    with open(ENV_FILE, "r", encoding="utf-8") as f:
        current_content = f.read()

    existing_keys = set()
    for line in current_content.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key = line.split("=")[0].strip()
            existing_keys.add(key)

    missing_lines = []
    for line in DEFAULT_ENV_CONTENT.splitlines():
        line_strip = line.strip()
        if line_strip and not line_strip.startswith("#") and "=" in line_strip:
            key = line_strip.split("=")[0].strip()
            if key not in existing_keys:
                missing_lines.append(line)

    if missing_lines:
        with open(ENV_FILE, "a", encoding="utf-8") as f:
            f.write("\n# --- AUTOMATICALLY ADDED MISSING VARIABLES ---\n")
            for missing_line in missing_lines:
                f.write(missing_line + "\n")
                print(f" -> Added missing variable: {missing_line.split('=')[0]}")
        print("[SUCCESS] The .env file has been updated!")
    else:
        print("[INFO] The .env file is fully up to date.")

if __name__ == "__main__":
    manage_env()