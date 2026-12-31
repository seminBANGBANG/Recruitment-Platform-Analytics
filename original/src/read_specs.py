from pathlib import Path
import json
from openpyxl import load_workbook

root = Path(__file__).resolve().parents[1] / "data" / "row data"
books = []
for path in sorted(root.rglob("*.xlsx")):
    wb = load_workbook(path, read_only=True, data_only=True)
    book = {"file": str(path), "sheets": []}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows(values_only=True):
            values = [str(v).strip() if v is not None else "" for v in row]
            while values and not values[-1]:
                values.pop()
            if any(values):
                rows.append(values)
        book["sheets"].append({"name": ws.title, "rows": rows})
    books.append(book)
    wb.close()

(Path(__file__).resolve().parents[1] / "work" / "specs.json").write_text(json.dumps(books, ensure_ascii=False, indent=2), encoding="utf-8")
for book in books:
    print(Path(book["file"]).name)
    for sheet in book["sheets"]:
        print("SHEET", sheet["name"], "nonempty rows", len(sheet["rows"]))
