# AI Beauty Product Ingredient Analyzer

A Streamlit web app that reads the ingredient list from a photo of a beauty product label, scores it for your skin type, explains it with an LLM, and lets you chat with a skincare assistant about the result.

## Features

- **OCR**: upload a JPG/PNG of an ingredient label and extract the text with Tesseract.
- **LLM cleanup**: GPT-4o-mini turns the noisy OCR text into a clean list of ingredient names.
- **Rule-based analysis**: each ingredient is looked up in `ingredients.json` (category, benefits, risk, comedogenic rating).
- **Safety score (0–100)** tailored to skin type (Oily, Dry, Sensitive, Normal, Combination), plus average comedogenic score and flagged Medium/High-risk ingredients.
- **AI insights**: a plain-language summary of what the product does, who should use it and cautions.
- **Skincare chatbot**: ask follow-up questions with the analysis as context.
- **Persistence**: users and their searches are stored in MySQL.

## Architecture

```
┌──────────────┐   image    ┌──────────────┐  raw text  ┌──────────────────┐
│  Streamlit   │ ─────────► │ services/ocr │ ─────────► │ services/        │
│   UI         │            │ (Tesseract)  │            │ llm_normalizer   │
│  (app.py)    │            └──────────────┘            │ (GPT-4o-mini)    │
│              │                                         └────────┬─────────┘
│              │  ingredient list                                 │
│              │ ◄────────────────────────────────────────────────┘
│              │
│              │  list + skin type   ┌──────────────────┐   ┌────────────────┐
│              │ ──────────────────► │ backend/analyzer │ ◄─│ingredients.json│
│              │ ◄────────────────── │ (scores, flags)  │   └────────────────┘
│              │  analysis dict      └──────────────────┘
│              │
│              │  analysis ─► services/ai_insights  (LLM summary)
│              │  analysis ─► services/chatbot      (LLM Q&A)
│              │
│              │  name/email/results ┌──────────┐   ┌─────────┐
│              │ ──────────────────► │ db/repo  │ ─►│  MySQL  │
└──────────────┘                     └──────────┘   └─────────┘
```

### Request flow ("Analyze Product")

1. User enters name, email, skin type and uploads a label image.
2. `extract_text_from_image` preprocesses the image (grayscale, autocontrast, sharpen) and runs Tesseract.
3. `normalize_ingredients_from_ocr` asks the LLM for strict JSON `{"ingredients": [...]}`.
4. `analyze_ingredients` matches each ingredient against the JSON database (unknown ingredients default to Low risk / 0 comedogenic) and computes the summary.
5. `generate_ai_insights` produces the written explanation.
6. `create_user` and `save_search` persist the result to MySQL.
7. Results are kept in `st.session_state` so the chatbot can answer follow-ups without re-running analysis.

## Project structure

```
AI_Beauty_Product_App/
├── app.py                  # Streamlit entry point (UI + orchestration)
├── ingredients.json        # Ingredient knowledge base (INCI name, category, benefits, risk, comedogenic)
├── requirements.txt        # Python dependencies
├── .env                    # Local configuration / secrets (never commit)
├── backend/
│   └── analyzer.py         # load_db, analyze_ingredients, calculate_safety
├── services/
│   ├── ocr.py              # Image preprocessing + Tesseract OCR
│   ├── llm_normalizer.py   # OCR text -> clean ingredient list (LLM)
│   ├── ai_insights.py      # LLM product explanation
│   └── chatbot.py          # Context-aware skincare chat
├── db/
│   ├── mysql_db.py         # SQLAlchemy engine
│   └── repo.py             # create_user, save_search
├── Testing_Services/       # Manual test scripts (OCR, DB, LLM cleaner)
└── Hashini Krishnamoorthy_SDD.docx   # Software design document
```

## Tech stack

| Layer | Technology |
|---|---|
| UI | Streamlit, pandas |
| OCR | Tesseract + pytesseract, Pillow |
| LLM | OpenAI `gpt-4o-mini` |
| Database | MySQL via SQLAlchemy + PyMySQL |
| Config | python-dotenv |

## Getting started

### Prerequisites

- Python 3.10+
- [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) installed (the code expects `C:\Program Files\Tesseract-OCR\tesseract.exe` on Windows; edit [services/ocr.py](services/ocr.py) if installed elsewhere)
- A running MySQL server
- An OpenAI API key

### 1. Create a virtual environment and install dependencies

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> `requirements.txt` currently has `pytesseract pillow` on one line; split them onto separate lines if pip complains.

### 2. Configure environment variables

Create a `.env` file in the project root:

```
OPENAI_API_KEY=your-openai-key
MYSQL_USER=root
MYSQL_PASSWORD=your-password
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DB=beauty_ai_db
```

The OpenAI client reads `OPENAI_API_KEY` from the environment.

### 3. Create the database

The code expects a database `beauty_ai_db` with two tables (schema inferred from `db/repo.py`):

```sql
CREATE DATABASE IF NOT EXISTS beauty_ai_db;
USE beauty_ai_db;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(255) NOT NULL
);

CREATE TABLE searches (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  ingredients TEXT,
  safety_score INT,
  avg_comedogenic FLOAT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### 4. Run the app

```powershell
streamlit run app.py
```

Open http://localhost:8501.

## How scoring works

- **Comedogenic score**: 0–5 per ingredient from `ingredients.json`; the app shows the average.
- **Safety score** starts at 100 and is reduced by penalties:
  - Oily: `comedogenic × 2`, plus 2 for Medium/High risk
  - Sensitive: 3 for each Medium/High-risk ingredient
  - Other skin types: `comedogenic`
- The penalty is normalised by `ingredients × 5`, so a higher score is safer.

## Testing

Manual scripts live in `Testing_Services/` and are run directly, for example:

```powershell
python Testing_Services/test_ocr.py
python Testing_Services/test_db.py
python Testing_Services/test_llm_cleaner.py
```

## Known issues / next steps

- **DB credentials in source**: `db/mysql_db.py` defines the MySQL settings directly instead of reading the `MYSQL_*` values from `.env`. Load them with `python-dotenv` (`os.getenv`) and add a `.gitignore` containing `.env` and `venv/`.
- `load_dotenv()` is not called anywhere, so `.env` is not currently loaded automatically.
- The Tesseract path is Windows-specific; make it configurable via an env var.
- A new `users` row is created on every analysis; consider looking up by email first (and a unique constraint).
- AI insights are regenerated on every Streamlit rerun (including each chat message); cache them in `st.session_state`.
- Ingredient lookup is exact-match on INCI name, so synonyms (e.g. "Water" vs "Aqua") may be treated as unknown.
- Replace the manual test scripts with `pytest` unit tests, mocking OpenAI and Tesseract.
