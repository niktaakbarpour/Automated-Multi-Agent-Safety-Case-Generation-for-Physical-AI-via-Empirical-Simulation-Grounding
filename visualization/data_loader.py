"""Small, source-bound readers and schema checks used by figure modules."""
from pathlib import Path
import csv, json

def load_json(path):
    """Read UTF-8 JSON without rewriting or normalizing the source artifact."""
    return json.loads(Path(path).read_text(encoding='utf-8'))

def load_csv_rows(path):
    """Load a CSV as dictionaries while tolerating an optional UTF-8 BOM."""
    with Path(path).open(newline='',encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))

def require_columns(rows, required, source='CSV'):
    """Raise a useful error if a source table lacks required fields."""
    columns=set(rows[0]) if rows else set()
    missing=set(required)-columns
    if missing:
        raise ValueError(f'{source} is empty or missing required columns: {sorted(missing)}')
