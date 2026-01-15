import json
import logging
import sys
from datetime import datetime

# Configure the root logger to print to stdout (console)
logger = logging.getLogger("api")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
logger.addHandler(handler)

def log_json(data: dict):
    """
    Helper to print a dictionary as a JSON line.
    Adds a timestamp if not present.
    """
    if "ts" not in data:
        data["ts"] = datetime.utcnow().isoformat() + "Z"
    
    # Dump to JSON string and print
    # parsing to json ensures strict JSON format required by [cite: 170]
    print(json.dumps(data))