#!/usr/bin/env python
import os
import sys
import json
import argparse
from typing import List, Dict, Any

# Ensure al-sheikh/backend is in Python path
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
backend_dir = os.path.join(root_dir, "al-sheikh", "backend")
if os.path.exists(backend_dir):
    sys.path.insert(0, backend_dir)

try:
    from app.schemas.kb import CustomKnowledgeSchema, RuleSchema
    from pydantic import ValidationError
except ImportError as e:
    print(f"Error: Could not import Pydantic models. Ensure PYTHONPATH includes al-sheikh/backend. Details: {e}")
    sys.exit(1)

def validate_custom_data(data: Dict[str, Any], filepath: str) -> bool:
    """Validates a single custom knowledge record."""
    try:
        # Extra explicit checks for required fields (missing fields)
        required_fields = [
            "reference_name", "description", "conditions_of_application",
            "agreement_level", "evidence_level", "verification_status",
            "documentation_confidence"
        ]
        missing = [f for f in required_fields if f not in data]
        if missing:
            print(f"[{filepath}] Validation Error: Missing required fields: {missing}")
            return False

        # Parse via Pydantic Schema which implements all the required rules
        CustomKnowledgeSchema(**data)
        return True
    except ValidationError as e:
        print(f"[{filepath}] Validation Error in Custom Record '{data.get('reference_name', 'UNKNOWN')}':")
        for error in e.errors():
            loc = " -> ".join(str(x) for x in error["loc"])
            print(f"  Field: {loc}")
            print(f"  Error: {error['msg']}")
        return False
    except ValueError as e:
        print(f"[{filepath}] Validation Error in Custom Record '{data.get('reference_name', 'UNKNOWN')}': {e}")
        return False

def validate_rule_data(data: Dict[str, Any], filepath: str) -> bool:
    """Validates a single rule record."""
    try:
        # Extra check to satisfy requirement 12: No dynamic code execution
        # Check preconditions and conclusions for any forbidden words like eval, exec, lambda
        # to ensure no dynamic code execution is involved.
        data_str = json.dumps(data)
        for term in ["eval(", "exec(", "lambda ", "__import__"]:
            if term in data_str:
                print(f"[{filepath}] Security Error: Dangerous code pattern detected: '{term}'")
                return False

        RuleSchema(**data)
        return True
    except ValidationError as e:
        print(f"[{filepath}] Validation Error in Rule '{data.get('rule_id', 'UNKNOWN')}':")
        for error in e.errors():
            loc = " -> ".join(str(x) for x in error["loc"])
            print(f"  Field: {loc}")
            print(f"  Error: {error['msg']}")
        return False
    except ValueError as e:
        print(f"[{filepath}] Validation Error in Rule '{data.get('rule_id', 'UNKNOWN')}': {e}")
        return False

def validate_file(filepath: str) -> bool:
    """Validates a single JSON file containing customs or rules (or a package)."""
    if filepath.endswith(".schema.json"):
        # Skip JSON schemas themselves
        return True
    if not filepath.endswith(".json"):
        # Ignore non-json files
        return True

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = json.load(f)
    except json.JSONDecodeError as e:
        print(f"[{filepath}] JSON Parsing Error: {e}")
        return False
    except Exception as e:
        print(f"[{filepath}] Error reading file: {e}")
        return False

    success = True

    # Check if this is a package structure with 'customs' and 'rules'
    if isinstance(content, dict) and ("customs" in content or "rules" in content):
        if "customs" in content:
            customs = content["customs"]
            if isinstance(customs, list):
                for item in customs:
                    if not validate_custom_data(item, filepath):
                        success = False
            else:
                print(f"[{filepath}] 'customs' key must be a list of custom records")
                success = False

        if "rules" in content:
            rules = content["rules"]
            if isinstance(rules, list):
                for item in rules:
                    if not validate_rule_data(item, filepath):
                        success = False
            else:
                print(f"[{filepath}] 'rules' key must be a list of rule records")
                success = False
        return success

    # Or if it's a list of items
    if isinstance(content, list):
        for idx, item in enumerate(content):
            if not isinstance(item, dict):
                print(f"[{filepath}] Element {idx} is not an object")
                success = False
                continue
            if "rule_id" in item:
                if not validate_rule_data(item, filepath):
                    success = False
            else:
                if not validate_custom_data(item, filepath):
                    success = False
        return success

    # Or a single object
    if isinstance(content, dict):
        if "rule_id" in content:
            return validate_rule_data(content, filepath)
        else:
            return validate_custom_data(content, filepath)

    print(f"[{filepath}] Invalid root JSON element. Must be an object or a list.")
    return False

def validate_directory(dirpath: str) -> bool:
    """Recursively validates all JSON files in a directory."""
    success = True
    for root, _, files in os.walk(dirpath):
        for file in files:
            if file.endswith(".json"):
                full_path = os.path.join(root, file)
                if not validate_file(full_path):
                    success = False
    return success

def main():
    parser = argparse.ArgumentParser(description="AL-SHEIKH Knowledge Base Validator")
    parser.add_argument("paths", nargs="+", help="Paths to files or directories to validate")
    args = parser.parse_args()

    overall_success = True
    for path in args.paths:
        if os.path.isdir(path):
            print(f"Validating package directory: {path}")
            if not validate_directory(path):
                overall_success = False
        elif os.path.isfile(path):
            print(f"Validating file: {path}")
            if not validate_file(path):
                overall_success = False
        else:
            print(f"Error: Path not found: {path}")
            overall_success = False

    if overall_success:
        print("Knowledge Base validation PASSED successfully.")
        sys.exit(0)
    else:
        print("Knowledge Base validation FAILED.")
        sys.exit(1)

if __name__ == "__main__":
    main()
