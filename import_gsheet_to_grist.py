import os
import requests
import pandas as pd
from flask import Flask, request, jsonify
import threading
import yaml

app = Flask(__name__) # для использования Webhook

# Загрузка конфига, что бы исспользовать несколько таблиц
def load_config():
    config_path = os.getenv("CONFIG_PATH", "config.yaml")
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        return {
            'grist': {
                'url': os.getenv("GRIST_URL", "http://192.168.0.116:8484"),
                'api_key': os.getenv("API_KEY", "101592dc0804e5e39bd94d0f732705ec45d06cd0")
            },
            'sync_interval': int(os.getenv("SYNC_INTERVAL", "30")),
            'tables': [{
                'name': 'Default',
                'google_sheet_id': os.getenv("SHEET_ID", "1CTzeT3A3P3W1eKLwLCu2zc7LAJDTNoxa9PC7ZDQoFhg"),
                'grist_doc_id': os.getenv("DOC_ID", "r5bS3bD3MFVXc4rN3wcNfA"),
                'enabled': True
            }]
        }

config = load_config()
GRIST_URL = config['grist']['url'].rstrip('/')
API_KEY = config['grist']['api_key']
SYNC_INTERVAL = config['sync_interval']

headers = {"Authorization": f"Bearer {API_KEY}"}

# Название для колонок A, B, C. и т.д.
def col_letter(n):
    result = ""
    while n >= 0:
        result = chr(n % 26 + 65) + result
        n = n // 26 - 1
    return result

# Функция синхронизации одной таблицы
def sync_table(table_config):
    name = table_config['name']
    sheet_id = table_config['google_sheet_id']
    doc_id = table_config['grist_doc_id']
    
    print(f"Синхронизация '{name}'...")
    
    # Загрузка таблици с Google
    CSV_URL = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=0"
    df = pd.read_csv(CSV_URL, header=None).dropna(how='all').reset_index(drop=True)
    df.columns = [col_letter(i) for i in range(len(df.columns))]
    
    # Получаем таблицу
    tables_url = f"{GRIST_URL}/api/docs/{doc_id}/tables"
    table_id = requests.get(tables_url, headers=headers).json()['tables'][0]['id']
    records_url = f"{GRIST_URL}/api/docs/{doc_id}/tables/{table_id}/records"
    
    # Синхронизация колонок
    columns_url = f"{GRIST_URL}/api/docs/{doc_id}/tables/{table_id}/columns"
    existing = {c['id'] for c in requests.get(columns_url, headers=headers).json()['columns']}
    needed = set(df.columns)
    
    for col in existing - needed - {'id', 'manualSort'}:
        requests.delete(f"{columns_url}/{col}", headers=headers)
    
    for col in needed - existing:
        requests.post(columns_url, json={"columns": [{"id": col, "fields": {"type": "Text"}}]}, headers=headers)
    
    # Получаем существующие записи
    existing_records = requests.get(records_url, headers=headers).json().get('records', [])
    existing_count = len(existing_records)
    
    # Добавляем только новые строки, не удаляя старые
    if len(df) > existing_count:
        new_rows = df.iloc[existing_count:]
        records = []
        for idx, row in new_rows.iterrows():
            record = {}
            for col in df.columns:
                value = row[col]
                if pd.isna(value):
                    record[col] = ""
                elif isinstance(value, (int, float)):
                    if pd.notna(value):
                        record[col] = float(value) if isinstance(value, float) else int(value)
                    else:
                        record[col] = ""
                else:
                    record[col] = str(value).strip()
            records.append({"fields": record})
        
        resp = requests.post(records_url, json={"records": records}, headers=headers)
        if resp.status_code in [200, 201]:
        else:
    else:
    return {"name": name, "rows": len(df), "new": max(0, len(df) - existing_count)}

# Функция синхронизации всех таблиц
def sync_data():
    results = []
    for table in config['tables']:
        if table.get('enabled', True):
            try:
                result = sync_table(table)
                results.append(result)
            except Exception as e:
                results.append({"name": table['name'], "error": str(e)})
    return {"status": "success", "tables": results}

# Webhook для пониторинга в real time
@app.route('/webhook', methods=['POST'])
def webhook():
    try:
        result = sync_data()
        return jsonify(result), 200
    except Exception as e:

# Endpoint для ручного запуска если поонадобиться
@app.route('/sync', methods=['GET'])
def manual_sync():
    try:
        result = sync_data()
        return jsonify(result), 200
    except Exception as e:

# Автоматическая синхронизация по таймеру, что бы комфортно
def auto_sync():
    import time
    sync_interval = int(os.getenv("SYNC_INTERVAL", "5"))  # время указываем в секундах
    while True:
        time.sleep(sync_interval)
        try:
            sync_data()
        except Exception as e:

# Первичная синхронизация при запуске, может занять время при большем количестве строк и столбцов
print("Первичная синхронизация при запуске...")
sync_data()

# Раскидуем на поотоки, что бы былоо быстрее
sync_thread = threading.Thread(target=auto_sync, daemon=True)
sync_thread.start()

# Запуск Flask 
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
