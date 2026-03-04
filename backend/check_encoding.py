import sys
sys.path.insert(0, 'C:/Users/admin/Desktop/scheduling')
from backend.app.db import SessionLocal
from backend.app.models.base_models import Route
db = SessionLocal()
try:
    companies = db.query(Route.company).distinct().all()
    print("Distinct companies in Route table (Hex and Decoded):")
    for (c,) in companies:
        if c:
            try:
                # Assuming the DB might have some encoding issues or the print is the issue
                # Let's just print as repr
                print(f"Company: {repr(c)}")
            except:
                pass
finally:
    db.close()
