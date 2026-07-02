# chinese_translation.py
import os
import re
import time
from dotenv import load_dotenv
from ebooklib import epub

# ==================== LOADING CONFIGURATION ====================
if not os.path.exists(".env"):
    print("CRITICAL ERROR: Missing .env file! Run setup_config.py first.")
    exit()

load_dotenv()

BOOK_NAME = os.getenv("BOOK_NAME", "Default_Book")
TARGET_LANGUAGE = os.getenv("TARGET_LANGUAGE", "Polish").strip()


# Helper function to get correct 2-letter iso code for prefixes
def get_lang_code(lang_name):
    mapping = {
        'polish': 'pl', 'english': 'en', 'spanish': 'es', 'german': 'de',
        'french': 'fr', 'italian': 'it', 'portuguese': 'pt', 'russian': 'ru',
        'japanese': 'ja', 'korean': 'ko', 'chinese': 'zh', 'ukrainian': 'uk',
        'czech': 'cs', 'dutch': 'nl', 'swedish': 'sv'
    }
    cleaned = lang_name.strip().lower()

    return mapping.get(cleaned, cleaned)


LANG_PREFIX = get_lang_code(TARGET_LANGUAGE)

# Priority Queue
PRIORITY_STR = os.getenv("PROVIDER_PRIORITY", "Gemini").strip()
PROVIDER_ORDER = [p.strip().lower() for p in PRIORITY_STR.split(",") if p.strip()]

# API Keys
DEEPSEEK_API_KEYS = [k.strip() for k in os.getenv("DEEPSEEK_API_KEY", "").split(",") if k.strip() and "YOUR_" not in k]
GEMINI_API_KEYS = [k.strip() for k in os.getenv("GEMINI_API_KEY", "").split(",") if k.strip() and "YOUR_" not in k]
GROQ_API_KEYS = [k.strip() for k in os.getenv("GROQ_API_KEY", "").split(",") if k.strip() and "YOUR_" not in k]
OPENAI_API_KEYS = [k.strip() for k in os.getenv("OPENAI_API_KEY", "").split(",") if k.strip() and "YOUR_" not in k]

# Models
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

def safe_float(env_val, default):
    try:
        return float(env_val)
    except:
        return default


DEEPSEEK_TEMP = safe_float(os.getenv("DEEPSEEK_TEMPERATURE", "0.3"), 0.3)
GEMINI_TEMP = safe_float(os.getenv("GEMINI_TEMPERATURE", "0.3"), 0.3)
GROQ_TEMP = safe_float(os.getenv("GROQ_TEMPERATURE", "0.3"), 0.3)
OPENAI_TEMP = safe_float(os.getenv("OPENAI_TEMPERATURE", "0.3"), 0.3)
TARGET_INTERVAL = safe_float(os.getenv("TARGET_INTERVAL", "4.5"), 4.5)

MERGE_CACHE_ON_FAILURE = os.getenv("MERGE_CACHE_ON_FAILURE", "True").strip().lower() in ("true", "1", "yes")
FORCE_RETRANSLATE = os.getenv("FORCE_RETRANSLATE", "False").strip().lower() in ("true", "1", "yes")
EXPORT_EPUB = os.getenv("EXPORT_EPUB", "True").strip().lower() in ("true", "1", "yes")
EXPORT_TXT = os.getenv("EXPORT_TXT", "True").strip().lower() in ("true", "1", "yes")

start_raw = os.getenv("CHAPTER_START", "").strip()
CHAPTER_START = int(start_raw) if start_raw.isdigit() else None
end_raw = os.getenv("CHAPTER_END", "").strip()
CHAPTER_END = int(end_raw) if end_raw.isdigit() else None

PROJECT_FOLDER = BOOK_NAME.replace(" ", "_")
SEGMENTS_FOLDER = os.path.join(PROJECT_FOLDER, "split_segments")
CACHE_FOLDER = os.path.join(PROJECT_FOLDER, "translation_cache")

os.makedirs(PROJECT_FOLDER, exist_ok=True)
os.makedirs(CACHE_FOLDER, exist_ok=True)


# ==================== UNIFIED SYSTEM PROMPT ====================
def get_shared_sys_prompt():
    return (f"You are a professional light novel and fantasy literature translator from Chinese to {TARGET_LANGUAGE}.\n"
            "Critical rules:\n"
            "1. Maintain the original style, pacing, and formatting of the text.\n"
            "2. Write Chinese full names traditionally as two SEPARATE capitalized words.\n"
            "3. Translate Western names written phonetically in Chinese back to their original counterparts.\n"
            "4. Do not translate Chinese names literally.\n"
            "5. Never cut off the text mid-sentence.\n"
            "6. CRITICAL: Output ONLY the translated text. Do NOT add ANY conversational filler, pleasantries, or intros like 'Here is the translation' or 'Oto tłumaczenie'.\n"
            "7. CRITICAL: Do NOT use Markdown formatting (do not use ** for bolding, do not use # for headings). Return raw, clean plain text.")


# ==================== AI PROVIDERS CLASSES ====================
class DeepSeekProvider:
    def __init__(self, api_key, index):
        self.name = f"DeepSeek (Key {index})"
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
        self.sys_instr = get_shared_sys_prompt()

    def translate(self, text):
        try:
            response = self.client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[
                    {"role": "system", "content": self.sys_instr},
                    {"role": "user", "content": f"Translate into {TARGET_LANGUAGE}:\n\n{text}"}
                ],
                temperature=DEEPSEEK_TEMP
            )
            return {"status": "SUCCESS", "text": response.choices[0].message.content}
        except Exception as e:
            err = str(e).lower()
            if "404" in err or "model" in err and "does not exist" in err: return {"status": "ERR_MODEL", "msg": f"Model '{DEEPSEEK_MODEL}' not found."}
            if "429" in err or "quota" in err or "balance" in err: return {"status": "ERR_LIMIT", "msg": err}
            return {"status": "ERR_NET", "msg": str(e)}


class GeminiProvider:
    def __init__(self, api_key, index):
        self.name = f"Gemini (Key {index})"
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self.sys_instr = get_shared_sys_prompt()

    def translate(self, text):
        from google.genai import types
        prompt = f"Translate the following text fragment into {TARGET_LANGUAGE}, adhering strictly to the system instructions:\n\n{text}"
        try:
            safety_settings = [
                types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                                    threshold=types.HarmBlockThreshold.BLOCK_NONE),
                types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                                    threshold=types.HarmBlockThreshold.BLOCK_NONE),
                types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                                    threshold=types.HarmBlockThreshold.BLOCK_NONE),
                types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                                    threshold=types.HarmBlockThreshold.BLOCK_NONE),
                types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_CIVIC_INTEGRITY,
                                    threshold=types.HarmBlockThreshold.BLOCK_NONE),
            ]

            response = self.client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config={
                    "system_instruction": self.sys_instr,
                    "temperature": GEMINI_TEMP,
                    "safety_settings": safety_settings
                }
            )

            if response and response.text:
                return {"status": "SUCCESS", "text": response.text}

            reason = "Unknown reason"
            if response and response.candidates:
                reason = getattr(response.candidates[0], 'finish_reason', 'No finish reason specified')

            enhanced_msg = (
                f"Empty response from Gemini. Reason: {reason}. "
                "NOTE: This is likely due to Google's hard safety filters blocking NSFW/Violence content. "
                "Switch to a less restrictive provider (e.g., Groq/OpenAI) for this package."
            )

            return {"status": "ERR", "msg": enhanced_msg}

        except Exception as e:
            err = str(e).lower()
            if "404" in err or "not_found" in err: return {"status": "ERR_MODEL",
                                                           "msg": f"Model '{GEMINI_MODEL}' not found."}
            if "429" in err or "quota" in err or "exhausted" in err: return {"status": "ERR_LIMIT", "msg": err}
            return {"status": "ERR_NET", "msg": str(e)}

class GroqProvider:
    def __init__(self, api_key, index):
        self.name = f"Groq (Key {index})"
        from groq import Groq
        self.client = Groq(api_key=api_key)
        self.sys_instr = get_shared_sys_prompt()

    def translate(self, text):
        try:
            response = self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": self.sys_instr},
                    {"role": "user", "content": f"Translate into {TARGET_LANGUAGE}:\n\n{text}"}
                ],
                temperature=GROQ_TEMP
            )
            return {"status": "SUCCESS", "text": response.choices[0].message.content}
        except Exception as e:
            err = str(e).lower()
            if "404" in err or "model" in err and "not found" in err: return {"status": "ERR_MODEL", "msg": f"Model '{GROQ_MODEL}' not found."}
            if "429" in err or "rate limit" in err: return {"status": "ERR_LIMIT", "msg": err}
            return {"status": "ERR_NET", "msg": str(e)}

class OpenAIProvider:
    def __init__(self, api_key, index):
        self.name = f"OpenAI (Key {index})"
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key)
        self.sys_instr = get_shared_sys_prompt()

    def translate(self, text):
        try:
            response = self.client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": self.sys_instr},
                    {"role": "user", "content": f"Translate into {TARGET_LANGUAGE}:\n\n{text}"}
                ],
                temperature=OPENAI_TEMP
            )
            return {"status": "SUCCESS", "text": response.choices[0].message.content}
        except Exception as e:
            err = str(e).lower()
            if "404" in err or "model" in err and "does not exist" in err: return {"status": "ERR_MODEL", "msg": f"Model '{OPENAI_MODEL}' not found."}
            if "429" in err or "quota" in err or "rate limit" in err: return {"status": "ERR_LIMIT", "msg": err}
            return {"status": "ERR_NET", "msg": str(e)}


# ==================== PROVIDER MANAGER ====================
active_providers = []

ds_idx = 0
gem_idx = 0
grq_idx = 0
oai_idx = 0

for p_name in PROVIDER_ORDER:
    if p_name == "deepseek":
        if ds_idx < len(DEEPSEEK_API_KEYS):
            try:
                import openai

                active_providers.append(DeepSeekProvider(DEEPSEEK_API_KEYS[ds_idx], ds_idx + 1))
                ds_idx += 1
            except ImportError:
                print("[WARNING] DeepSeek requires 'openai'. Skipping.")
        else:
            print("[WARNING] DeepSeek requested in priority, but no more API keys available. Skipping.")

    elif p_name == "gemini":
        if gem_idx < len(GEMINI_API_KEYS):
            active_providers.append(GeminiProvider(GEMINI_API_KEYS[gem_idx], gem_idx + 1))
            gem_idx += 1
        else:
            print("[WARNING] Gemini requested in priority, but no more API keys available. Skipping.")

    elif p_name == "groq":
        if grq_idx < len(GROQ_API_KEYS):
            try:
                import groq

                active_providers.append(GroqProvider(GROQ_API_KEYS[grq_idx], grq_idx + 1))
                grq_idx += 1
            except ImportError:
                print("[WARNING] Groq requires 'groq' library. Skipping.")
        else:
            print("[WARNING] Groq requested in priority, but no more API keys available. Skipping.")

    elif p_name == "openai":
        if oai_idx < len(OPENAI_API_KEYS):
            try:
                import openai

                active_providers.append(OpenAIProvider(OPENAI_API_KEYS[oai_idx], oai_idx + 1))
                oai_idx += 1
            except ImportError:
                print("[WARNING] OpenAI requires 'openai' library. Skipping.")
        else:
            print("[WARNING] OpenAI requested in priority, but no more API keys available. Skipping.")

    else:
        print(f"[WARNING] Unknown provider '{p_name}' found in PROVIDER_PRIORITY.")

def translate_text(content_ch, current_provider_idx, max_retries=2):
    while current_provider_idx < len(active_providers):
        provider = active_providers[current_provider_idx]
        for retry in range(1, max_retries + 1):
            res = provider.translate(content_ch)
            status = res["status"]

            if status == "SUCCESS":
                return {"text": res["text"], "new_idx": current_provider_idx}
            elif status == "ERR_MODEL":
                print(f"\n[X] [CRITICAL MODEL ERROR - {provider.name}]: {res['msg']}")
                break
            elif status == "ERR_LIMIT":
                print(f"\n    ⚠️ [RATE LIMIT on {provider.name} (ATTEMPT {retry}/{max_retries})]")
                if "perday" in res["msg"] or "quota" in res["msg"] or "insufficient_quota" in res["msg"]:
                    print(f"    [X] {provider.name} daily quota exhausted!")
                    break
                wait_time = 25 * retry
                print(f"    [STATUS]: Minute rate limit. Waiting {wait_time}s...")
                time.sleep(wait_time)
            else:
                print(f"    [ERROR LOG - {provider.name}]: {res.get('msg', 'Unknown Error')}")
                time.sleep(10)

        if current_provider_idx + 1 < len(active_providers):
            next_provider = active_providers[current_provider_idx + 1]
            print("\n" + "=" * 80)
            print(f"[WARNING] {provider.name} FAILED or EXHAUSTED QUOTA.")
            ans = input(
                f"--> Do you want to switch to your backup provider ({next_provider.name})? [Y/N]: ").strip().lower()
            print("=" * 80 + "\n")
            if ans in ["y", "yes", "tak", "t"]:
                print(f" -> <-  Switching engine to {next_provider.name}...")
                print(f"    [!] Retrying current package via {next_provider.name}...")
                current_provider_idx += 1
                continue
            else:
                print("[X] Provider switch canceled by user.")
                return {"text": None, "new_idx": current_provider_idx}
        else:
            print(f"\n[X] {provider.name} failed and you have no backup providers left enabled in .env.")
            return {"text": None, "new_idx": current_provider_idx}
    return {"text": None, "new_idx": current_provider_idx}


# ==================== MAIN PROCESS ====================
def clean_and_format_html(text):
    text = text.replace("```html", "").replace("```markdown", "").replace("```", "")

    lines = text.split("\n")
    html_content = "<html><body>"
    for line in lines:
        line = line.strip()
        if not line: continue
        if line.startswith("###") or "Tom" in line or "Rozdział" in line or "Volume" in line or "Chapter" in line:
            html_content += f"<h2>{line.replace('###', '').strip()}</h2>\n"
        else:
            html_content += f"<p>{line}</p>\n"
    html_content += "</body></html>"
    return html_content


def main_process():
    if not active_providers:
        print("\n[X] CRITICAL ERROR: No AI providers configured!")
        print("Enable at least one provider (USE_GEMINI, USE_GROQ, USE_OPENAI) and add its API Key in .env.")
        return

    if not os.path.exists(SEGMENTS_FOLDER):
        print(f"ERROR: Project folder '{SEGMENTS_FOLDER}' does not exist. Run book_splitter.exe first!")
        return

    files_in_folder = [f for f in os.listdir(SEGMENTS_FOLDER) if f.endswith(".txt")]
    if not files_in_folder:
        print(f"⚠️ ERROR: Folder '{SEGMENTS_FOLDER}' is empty!")
        return

    temp_list = []
    for file_name in files_in_folder:
        match = re.search(r"ch_(\d+)(?:_to_(\d+))?", file_name)
        if match:
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else start
            temp_list.append((start, end, file_name))

    abs_min_folder = min([x[0] for x in temp_list]) if temp_list else 0
    abs_max_folder = max([x[1] for x in temp_list]) if temp_list else 0

    real_start = CHAPTER_START if CHAPTER_START is not None else abs_min_folder
    real_end = CHAPTER_END if CHAPTER_END is not None else abs_max_folder

    if real_start > real_end:
        print(f"\n[X] CRITICAL ERROR: CHAPTER_START ({real_start}) > CHAPTER_END ({real_end})!")
        return

    consent_required = False
    safeguard_message = ""

    if CHAPTER_START is None and CHAPTER_END is None:
        consent_required = True
        safeguard_message = f"⚠️  [FULL TRANSLATION]: Translate ALL available packages (from ch_{abs_min_folder} to ch_{abs_max_folder})?"
    elif CHAPTER_START is not None and CHAPTER_END is None:
        consent_required = True
        safeguard_message = f"⚠️  [TRANSLATION TO THE END]: Translate from ch_{CHAPTER_START} to the END (ch_{abs_max_folder})?"
    elif CHAPTER_START is None and CHAPTER_END is not None:
        consent_required = True
        safeguard_message = f"⚠️  [TRANSLATION FROM BEGINNING]: Translate from BEGINNING (ch_{abs_min_folder}) to ch_{CHAPTER_END}?"

    if consent_required:
        print("\n" + "!" * 80)
        response = input(f"{safeguard_message}\n--> Type [Yes / Y] to confirm: ").strip().lower()
        print("!" * 80 + "\n")
        if response not in ["y", "yes"]:
            print("[X] Translation canceled by user.")
            return

    package_list = [p for p in temp_list if not (p[1] < real_start or p[0] > real_end)]
    package_list.sort(key=lambda x: x[0])

    if not package_list:
        print("ERROR: No packages found matching the selected range.")
        return

    if not os.path.exists(CACHE_FOLDER):
        os.makedirs(CACHE_FOLDER)

    if FORCE_RETRANSLATE:
        existing_target_cache = [f for start, end, f in package_list if
                                 os.path.exists(os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{f}"))]
        if existing_target_cache:
            print("\n" + "!" * 80)
            print(
                f"⚠️  [FORCE RETRANSLATE]: Found {len(existing_target_cache)} existing translation(s) for '{TARGET_LANGUAGE}'.")
            ans = input("---> Are you sure you want to OVERWRITE (delete and re-translate) them? [Y/N]: ").strip().lower()
            print("!" * 80 + "\n")
            if ans in ["y", "yes", "tak", "t"]:
                print("[DEL] Deleting old cache files to force re-translation...")
                for f in existing_target_cache:
                    try:
                        os.remove(os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{f}"))
                    except:
                        pass
            else:
                print("[✔] Overwrite canceled. Existing files will be skipped (cache maintained).")
    else:
        print(f"\n[INFO] FORCE_RETRANSLATE is False. Any existing translations for '{TARGET_LANGUAGE}' will be safely skipped to save API costs.")

    start_time_total = time.time()
    error_occurred = False
    current_idx = 0

    print(f"--- PHASE 1: TRANSLATION [{BOOK_NAME}] (Language: {TARGET_LANGUAGE} | Prefix: {LANG_PREFIX}_) ---")
    print(f"Active engines queue: {[p.name for p in active_providers]}")

    for i, (start, end, file_name) in enumerate(package_list, start=1):
        cache_path = os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{file_name}")

        if os.path.exists(cache_path):
            print(f"[{i}/{len(package_list)}] [CACHE] Skipping -> {file_name}")
            continue

        print(f"[{i}/{len(package_list)}] Sending package: {file_name} (via {active_providers[current_idx].name})...")
        with open(os.path.join(SEGMENTS_FOLDER, file_name), "r", encoding="utf-8") as f:
            chinese_text = f.read()

        t_start = time.time()
        trans_result = translate_text(chinese_text, current_idx)
        translation = trans_result["text"]
        current_idx = trans_result["new_idx"]
        duration = time.time() - t_start

        if not translation:
            error_occurred = True
            break

        with open(cache_path, "w", encoding="utf-8") as f_out:
            f_out.write(translation)
        print(f"    [OK] Cache saved ({duration:.1f}s)")

        if TARGET_INTERVAL - duration > 0:
            time.sleep(TARGET_INTERVAL - duration)

    if error_occurred and not MERGE_CACHE_ON_FAILURE:
        print("\n[STOP]: Execution halted without assembling the files.")
        return

    print("\n--- PHASE 2: BUILDING OUTPUT FILES ---")
    packages_to_merge = []
    numbers_for_filename = []
    for start, end, file_name in package_list:
        if os.path.exists(os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{file_name}")):
            packages_to_merge.append((start, end, file_name))
            numbers_for_filename.extend([start, end])

    if not packages_to_merge:
        print("CRITICAL ERROR: No translated files found.")
        return

    print("-> Cleaning up old output files for this language...")
    for old_file in os.listdir(PROJECT_FOLDER):
        if old_file.startswith(f"{PROJECT_FOLDER}_{LANG_PREFIX}_ch_") and (
                old_file.endswith(".epub") or old_file.endswith(".txt")):
            try:
                os.remove(os.path.join(PROJECT_FOLDER, old_file))
            except Exception:
                pass

    output_name_epub = f"{PROJECT_FOLDER}_{LANG_PREFIX}_ch_{min(numbers_for_filename)}_to_{max(numbers_for_filename)}.epub"
    output_name_txt = f"{PROJECT_FOLDER}_{LANG_PREFIX}_ch_{min(numbers_for_filename)}_to_{max(numbers_for_filename)}.txt"

    # 1. EXPORT TO EPUB
    if EXPORT_EPUB:
        print("-> Generating EPUB file...")
        book = epub.EpubBook()
        book.set_identifier(
            f"id_{PROJECT_FOLDER}_{LANG_PREFIX}_{min(numbers_for_filename)}_{max(numbers_for_filename)}")
        book.set_title(BOOK_NAME.replace("_", " "))
        book.set_language(LANG_PREFIX)
        epub_chapters = []

        for i, (start, end, file_name) in enumerate(packages_to_merge, start=1):
            with open(os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{file_name}"), "r", encoding="utf-8") as f:
                html_content = clean_and_format_html(f.read())
            title = f"Chapters {start}-{end}" if start != end else f"Chapter {start}"
            chapter = epub.EpubHtml(title=title, file_name=f"chap_{str(i).zfill(2)}.xhtml", lang=LANG_PREFIX)
            chapter.content = html_content
            book.add_item(chapter)
            epub_chapters.append(chapter)

        book.toc = tuple(epub_chapters)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav"] + epub_chapters

        output_path_epub = os.path.join(PROJECT_FOLDER, output_name_epub)
        epub.write_epub(output_path_epub, book, {})
        print(f"   [DONE] {output_name_epub}")

    # 2. EXPORT TO TXT
    if EXPORT_TXT:
        print("-> Generating TXT file...")
        output_path_txt = os.path.join(PROJECT_FOLDER, output_name_txt)

        with open(output_path_txt, "w", encoding="utf-8") as f_out:
            f_out.write(f"TITLE: {BOOK_NAME.replace('_', ' ')}\n")
            f_out.write(f"LANGUAGE: {TARGET_LANGUAGE}\n\n")

            for start, end, file_name in packages_to_merge:
                with open(os.path.join(CACHE_FOLDER, f"{LANG_PREFIX}_{file_name}"), "r", encoding="utf-8") as f_in:
                    f_out.write(f_in.read() + "\n\n")
        print(f"   [DONE] {output_name_txt}")

    total_time = int(time.time() - start_time_total)
    print(f"\n==================================================")
    print(f"Operation time: {total_time // 60}m {total_time % 60}s")
    print(f"All files have been saved to the '{PROJECT_FOLDER}' folder.")
    print(f"==================================================")


if __name__ == "__main__":
    main_process()