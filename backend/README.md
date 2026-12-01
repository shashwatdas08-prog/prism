# PRISM Backend

Determinstic Financial Forensic & Tax Leakage Graph Engine

## Setup

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
./venv/Scripts/activate  # Windows
pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --reload
```