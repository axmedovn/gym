import sys
import traceback

def check_backend():
    print("Testing FastAPI app initialization...")
    try:
        from app.main import app
        print("App initialized successfully!")
    except Exception as e:
        print("Error during app initialization:")
        traceback.print_exc()
        sys.exit(1)
        
    print("\nScanning for common SQLAlchemy await issues...")
    import os
    import re
    
    missing_await_pattern = re.compile(r'(?<!await\s)db\.(execute|scalar|get|commit|flush)\(')
    
    for root, dirs, files in os.walk('app'):
        for file in files:
            if file.endswith('.py'):
                path = os.path.join(root, file)
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    matches = missing_await_pattern.finditer(content)
                    for match in matches:
                        line_no = content[:match.start()].count('\n') + 1
                        line = content.split('\n')[line_no - 1].strip()
                        # Allow db.add and db.delete (wait, delete needs await? wait db.delete(obj) -> yes, db.delete is synchronous but sometimes people await it in async sessions). Actually, db.delete(obj) is synchronous in SQLAlchemy 2.0. db.commit() is async. db.flush() is async.
                        print(f"Warning: Possible missing await in {path}:{line_no} -> {line}")
                        
check_backend()
