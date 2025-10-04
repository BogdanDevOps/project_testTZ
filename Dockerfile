FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY import_gsheet_to_grist.py .

CMD ["python", "import_gsheet_to_grist.py"]
