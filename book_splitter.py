import os
import re
from dotenv import load_dotenv

# ==================== LOADING GLOBAL CONFIGURATION ====================
if not os.path.exists(".env"):
    print("CRITICAL ERROR: Missing .env file! Run setup_config.py first.")
    exit()

load_dotenv()

BOOK_NAME = os.getenv("BOOK_NAME", "My_Novel")
SOURCE_TXT_FILE = os.getenv("SOURCE_TXT_FILE", "SilverDrgn_text.txt")
CHAPTER_PATTERN = os.getenv("CHAPTER_PATTERN", "AUTO").strip()

try:
    MAX_CHARS_PER_PACKAGE = int(os.getenv("MAX_CHARS_PER_PACKAGE", "4500"))
except ValueError:
    MAX_CHARS_PER_PACKAGE = 4500

start_raw = os.getenv("CHAPTER_START", "").strip()
CHAPTER_START = int(start_raw) if start_raw.isdigit() else None

end_raw = os.getenv("CHAPTER_END", "").strip()
CHAPTER_END = int(end_raw) if end_raw.isdigit() else None

PROJECT_FOLDER = BOOK_NAME.replace(" ", "_")
OUTPUT_FOLDER = os.path.join(PROJECT_FOLDER, "split_segments")


# ======================================================================

def chinese_to_arabic(cn_str):
    """Converts Chinese numerals (e.g., 三百四十二, 第四章, or standard '123') to an int."""
    cn_str = cn_str.strip()
    if cn_str.isdigit():
        return int(cn_str)

    cn_digits = {'零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
    cn_units = {'十': 10, '百': 100, '千': 1000}

    total = 0
    unit = 1
    for char in reversed(cn_str):
        if char in cn_units:
            current_unit = cn_units[char]
            if current_unit > unit:
                unit = current_unit
            else:
                unit = unit * current_unit
        elif char in cn_digits:
            total += cn_digits[char] * unit

    if cn_str.startswith('十') and total < 20:
        total += 10

    return total if total > 0 else None


def auto_detect_pattern(full_text):
    """Tests a database of popular Chinese chapter markers and selects a working one."""
    test_templates = {
        "Reader Parser Style (分卷阅读 X)": r"(?:分卷阅读|.卷阅读|分.阅读|分卷.读|分卷阅.)\s*([0-9a-zA-Z一二三四五六七八九十百千]+)",
        "Classic Novel Style (第 X 章/回/卷)": r"第\s*([0-9一二三四五六七八九十百千]+)\s*[章回卷节]"
    }

    if CHAPTER_PATTERN != "AUTO":
        print(f" !  Using user-forced pattern from .env: {CHAPTER_PATTERN}")
        return CHAPTER_PATTERN

    print("[Searching] [AUTO-DETECTION]: Analyzing the structure of the Chinese text file...")
    for name, regex in test_templates.items():
        matches = list(re.finditer(regex, full_text))
        if matches:
            print(f"[✔] Success! Detected format: '{name}' (Found {len(matches)} markers).")
            return regex

    return None


def intelligent_book_packaging(file_path, output_folder, max_chars_per_package=4500, chapter_start=None,
                               chapter_end=None):
    if not os.path.exists(file_path):
        print(f"CRITICAL ERROR: Source file '{file_path}' does not exist!")
        return

    with open(file_path, "r", encoding="utf-8") as f:
        full_text = f.read()

    matched_regex = auto_detect_pattern(full_text)
    if not matched_regex:
        print("[X] CRITICAL ERROR: The script was unable to automatically identify the chapter structure.")
        print("   Please enter the appropriate regex into CHAPTER_PATTERN in your .env file.")
        return

    matches = list(re.finditer(matched_regex, full_text))

    raw_matches = []
    for m in matches:
        arabic_num = chinese_to_arabic(m.group(1))
        if arabic_num is not None:
            raw_matches.append((arabic_num, m))

    if not raw_matches:
        print("ERROR: Headers detected, but their numbering could not be interpreted.")
        return

    # =================================================================================
    # DUAL-LAYER MATHEMATICAL FILTER (Anti-ToC & Strict Monotonic Sequence Enforcer)
    # =================================================================================

    # LAYER 1: Max Content Length (Ignore ToC clusters by selecting matches with the most text following them)
    scored_matches = []
    for i in range(len(raw_matches)):
        num, match = raw_matches[i]
        start_pos = match.start()
        end_pos = raw_matches[i + 1][1].start() if i + 1 < len(raw_matches) else len(full_text)
        content_len = end_pos - start_pos
        scored_matches.append((num, match, content_len))

    best_matches_dict = {}
    for num, match, content_len in scored_matches:
        if num not in best_matches_dict:
            best_matches_dict[num] = (match, content_len)
        else:
            if content_len > best_matches_dict[num][1]:
                best_matches_dict[num] = (match, content_len)

    matches_by_pos = sorted([(num, data[0]) for num, data in best_matches_dict.items()], key=lambda x: x[1].start())

    # LAYER 2: Longest Increasing Subsequence (Drops out-of-order anomalies like references to future chapters)
    if matches_by_pos:
        lis_dp = []
        for i in range(len(matches_by_pos)):
            current_best = []
            for j in range(i):
                if matches_by_pos[i][0] > matches_by_pos[j][0]:
                    if len(lis_dp[j]) > len(current_best):
                        current_best = lis_dp[j]
            lis_dp.append(current_best + [matches_by_pos[i]])

        filtered_matches = max(lis_dp, key=len)
        dropped = len(matches_by_pos) - len(filtered_matches)
        if dropped > 0:
            print(
                f" [CLEANUP]: Removed {dropped} out-of-order/fake marker(s) to guarantee a strict numerical sequence.")

        matches_by_pos = filtered_matches

    # =================================================================================

    all_detected_numbers = [x[0] for x in matches_by_pos]
    if not all_detected_numbers:
        print("ERROR: No valid chapters left after cleanup.")
        return

    abs_first = min(all_detected_numbers)
    abs_last = max(all_detected_numbers)

    # --- INTERACTIVE SAFEGUARD ---
    consent_required = False
    message = ""

    if chapter_start is None and chapter_end is None:
        consent_required = True
        message = f"⚠️  [ENTIRE BOOK]: Are you sure you want to split the text from ch_{abs_first} to ch_{abs_last}?"
    elif chapter_start is not None and chapter_end is None:
        consent_required = True
        message = f"⚠️  [TO THE END]: Are you sure you want to split the text from ch_{chapter_start} to the very end (ch_{abs_last})?"
    elif chapter_start is None and chapter_end is not None:
        consent_required = True
        message = f"⚠️  [FROM THE BEGINNING]: Are you sure you want to split the text from the beginning (ch_{abs_first}) to ch_{chapter_end}?"

    if consent_required:
        print("\n" + "!" * 80)
        response = input(f"{message}\n--> Type [Yes / Y] to confirm: ").strip().lower()
        print("!" * 80 + "\n")
        if response not in ["y", "yes"]:
            print("[X] Canceled.")
            return

    real_start = chapter_start if chapter_start is not None else abs_first
    real_end = chapter_end if chapter_end is not None else abs_last

    chapters = []
    for idx, (number_int, match) in enumerate(matches_by_pos):
        if number_int < real_start or number_int > real_end:
            continue

        start_index = match.start()
        if idx + 1 < len(matches_by_pos):
            end_index = matches_by_pos[idx + 1][1].start()
        else:
            end_index = len(full_text)

        content = full_text[start_index:end_index].strip()
        chapters.append((str(number_int), content))

    if not chapters:
        print(f"ERROR: No chapters found within the range ({real_start} - {real_end}).")
        return

    print(f"\n[PROJECT: {BOOK_NAME}] | Working range: ch_{real_start} to ch_{real_end}")
    print(f"-> Preparing to package {len(chapters)} chapters...")

    prev_num = None
    for num_str, _ in chapters:
        current_num = int(num_str)
        if prev_num is not None and current_num != prev_num + 1:
            print(f"[WARNING]: Gap detected! Missing chapter(s) between ch_{prev_num} and ch_{current_num}.")
        prev_num = current_num

    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    print(f"-> Cleaning up previous packages in the output folder...")
    for old_file in os.listdir(output_folder):
        if old_file.endswith(".txt") and "package_" in old_file:
            os.remove(os.path.join(output_folder, old_file))

    package_content = ""
    package_chapters = []
    package_counter = 1

    for number, content in chapters:
        if len(package_content) + len(content) > max_chars_per_package and package_content != "":
            save_package(output_folder, package_counter, package_chapters, package_content)
            package_counter += 1
            package_content = content
            package_chapters = [number]
        else:
            package_content = package_content + "\n\n" + content if package_content else content
            package_chapters.append(number)

    if package_content:
        save_package(output_folder, package_counter, package_chapters, package_content)

    print(f"\n[✔] Success! Split packages are waiting in: {output_folder}")


def save_package(folder, package_id, chapter_list, content):
    from_chapter = chapter_list[0]
    to_chapter = chapter_list[-1]
    file_name = f"package_{str(package_id).zfill(2)}_ch_{from_chapter}.txt" if from_chapter == to_chapter else f"package_{str(package_id).zfill(2)}_ch_{from_chapter}_to_{to_chapter}.txt"

    with open(os.path.join(folder, file_name), "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Saved -> {file_name} | Characters: {len(content)}")


if __name__ == "__main__":
    intelligent_book_packaging(
        file_path=SOURCE_TXT_FILE,
        output_folder=OUTPUT_FOLDER,
        max_chars_per_package=MAX_CHARS_PER_PACKAGE,
        chapter_start=CHAPTER_START,
        chapter_end=CHAPTER_END
    )