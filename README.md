# nQode-practical-assignment

# AI Expense Processing Pipeline

An AI-powered expense processing pipeline that analyzes employee invoices and receipts, extracts relevant information, and evaluates expense claims against a predefined company expense policy.

The application uses Google Gemini for document understanding and Python for deterministic policy enforcement. Each claim receives one of three decisions: `APPROVED`, `REJECTED`, or `MANUAL_REVIEW`.

## Features

- **PDF processing:** Analyzes invoices and receipts directly using Gemini, including scanned documents.
- **Structured extraction:** Extracts vendor information, document number, date, currency, total amount, line items, and other relevant details.
- **AI-powered classification:** Categorizes expenses into meal, transport, accommodation, equipment, software, services, or other.
- **Deterministic policy enforcement:** Applies expense rules in Python rather than relying on the AI model to make approval decisions.
- **Duplicate detection:** Identifies potentially duplicated expense claims.
- **Error handling:** Retries temporary API failures and continues processing when individual documents cannot be analyzed.
- **Caching:** Stores successful extractions to avoid unnecessary API requests on subsequent runs.
- **CSV output:** Generates a `results.csv` file containing the decision and explanation for every claim.

## Requirements

- Python 3.10+
- Google Gemini API key
- Internet connection

## Installation and Usage

### 1. Clone the repository

```bash
git clone https://github.com/Klincov/nQode-practical-assignment.git
cd nQode-practical-assignment
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the API key

Obtain a Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys).

Copy the example environment file:

```bash
cp .env.example .env
```

On Windows, you can also copy the file manually.

Add your API key to `.env`:

```env
GEMINI_API_KEY=your-api-key
```

Optional configuration:

```env
# Gemini model
GEMINI_MODEL=gemini-flash-lite-latest

# Maximum API requests per minute
REQUESTS_PER_MINUTE=10
```

The default configuration uses `gemini-flash-lite-latest` and limits requests to 15 per minute.

**Never commit your `.env` file or API key to the repository.**

### 5. Run the pipeline

```bash
python main.py
```

By default, the application expects the following structure:

```text
data/
├── claims.csv
└── documents/
    ├── document_156.pdf
    ├── document_180.pdf
    └── ...
```

The pipeline reads `claims.csv`, processes the corresponding PDF documents, and generates `results.csv` in the project root.

Custom input and output paths can also be provided:

```bash
python main.py --claims data/claims.csv --documents data/documents --output results.csv
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main application and business logic |
| Google Gemini API | PDF analysis and information extraction |
| Pydantic | Structured output validation |
| Google Gen AI SDK | Gemini API integration |
| httpx2 | HTTP transport and network error handling |
| python-dotenv | Environment variable management |
| CSV | Input claims and output results |

## Architecture and Processing Flow

The application separates document understanding from business rule enforcement. The AI model is responsible for extracting information, while Python handles calculations and final decisions.

### 1. Input Loading

The pipeline loads:
- `claims.csv`, containing employee information, claimed amounts, descriptions, and document references.
- PDF invoices and receipts from the documents directory.
- `policy.md`, containing the expense policy used as context during extraction.

### 2. AI-Powered Information Extraction

Each PDF is sent to Google Gemini along with the corresponding claim description and expense policy.

The model extracts structured information, including:

- Vendor name and tax identification number.
- Document number, date, and time.
- Currency and total amount.
- Individual line items and their amounts.
- Expense categories.
- Transport type, where applicable.
- Alcohol and personal expense indicators.
- Number of accommodation nights.
- Business purpose and client information.
- Whether the claim description matches the document.

The response follows a predefined Pydantic schema and is validated before further processing.

The model does not make the final approval decision.

### 3. Business Rule Evaluation

The extracted information is passed to `expense_pipeline/rules.py`, where deterministic Python logic evaluates the claim.

The implemented rules include:

| Category / Condition | Policy |
|---|---|
| Meals | Maximum 30 EUR |
| Meals with a client | Maximum 80 EUR, with the client's name stated |
| Public transport | Always approved, subject to integrity checks |
| Taxi | Must have a business purpose |
| Accommodation | Maximum 120 EUR per night |
| Equipment, software, services | Up to and including 200 EUR |
| Purchases exceeding 200 EUR | Manual review |
| Alcohol | Not reimbursed |
| Personal expenses | Not reimbursed |
| Missing business purpose | Rejected |
| Mismatched claimed and document amounts | Manual review |
| Duplicate documents | Manual review |
| Credit notes | Manual review |

When multiple expense categories appear on one document, the category with the largest combined line-item total is selected.

### 4. Decision and Explanation

Each claim receives one of three possible decisions:

- `APPROVED` – The expense satisfies the applicable policy rules.
- `REJECTED` – A clear policy violation has been identified.
- `MANUAL_REVIEW` – The claim contains inconsistencies, requires additional verification, or cannot be reliably processed automatically.

Every decision includes a short human-readable explanation. Manual review explanations indicate what the reviewer should verify.

### 5. Results Export

The final results are written to `results.csv` with the following columns:

| Column | Description |
|---|---|
| `id` | Original claim identifier |
| `category` | Detected expense category |
| `amount_eur` | Document amount in EUR, rounded to two decimal places |
| `decision` | Final processing decision |
| `reasoning` | Explanation of the decision |

## API Rate Limiting and Error Handling

The application includes mechanisms to handle temporary API failures and avoid exceeding configured request limits.

- **Rate limiting:** Enforces a minimum interval between API requests, configurable through `REQUESTS_PER_MINUTE`.
- **Exponential backoff:** Retries temporary HTTP errors, including 408, 429, and 5xx responses, as well as network errors and invalid model responses.
- **Retry limit:** Allows up to six attempts per document.
- **Failure isolation:** If an individual document cannot be processed after retries, the claim is marked for manual review and processing continues.
- **Caching:** Successful extractions are stored locally in `.cache/`. Cache keys account for the document contents, model, prompt, claim description, and extraction schema.

Invalid API credentials and other non-retryable API errors stop execution immediately.

## Project Structure

```text
expense-pipeline/
│
├── data/
│   ├── claims.csv
│   └── documents/
│       └── *.pdf
│
├── expense_pipeline/
│   ├── __init__.py
│   ├── extractor.py
│   ├── models.py
│   ├── pipeline.py
│   └── rules.py
│
├── .env.example
├── .gitignore
├── main.py
├── policy.md
├── requirements.txt
├── results.csv
└── README.md
```

**Module responsibilities:**

- `main.py` – Command-line interface, configuration, and application entry point.
- `extractor.py` – Gemini integration, PDF extraction, caching, rate limiting, and retries.
- `models.py` – Pydantic schemas, enums, and application data structures.
- `pipeline.py` – Input loading, document processing, and CSV export.
- `rules.py` – Expense classification, duplicate detection, and policy enforcement.
- `policy.md` – Expense policy provided to the AI model.

## Design Decisions and Limitations

The implementation prioritizes predictable decisions and minimizing unnecessary AI requests.

- AI is used for interpreting unstructured documents, while financial thresholds and approval decisions are handled by deterministic code.
- Structured model responses reduce the need for fragile text parsing.
- Successful extractions are cached to reduce API usage and make subsequent runs faster.
- Claims that cannot be reliably processed are sent for manual review rather than being automatically approved.

Some limitations and potential improvements include:

- Improved duplicate detection for documents with missing or inconsistent invoice numbers.
- Support for currency conversion using historical exchange rates.
- More extensive verification of extracted amounts against the original PDF.
- Additional validation for mixed eligible and non-eligible line items.
- A dedicated interface for reviewing manually flagged claims.
- Persistent processing history and cross-run duplicate tracking.

The current implementation also uses a small number of additional assumptions where the expense policy does not specify an exact outcome. These are handled in the Python decision logic and can be adjusted as business requirements become more precise.

