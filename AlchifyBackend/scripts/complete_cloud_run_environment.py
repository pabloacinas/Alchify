"""Prepare an environment file for the deployment workflow; never print values."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alchify.environment_catalog import complete_environment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service_json")
    parser.add_argument("output")
    args = parser.parse_args()
    service = json.loads(Path(args.service_json).read_text(encoding="utf-8"))
    variables = service["spec"]["template"]["spec"]["containers"][0].get("env", [])
    if any("valueFrom" in item for item in variables):
        raise SystemExit("Secret references must be preserved with a dedicated deployment path.")
    values = {item["name"]: item.get("value", "") for item in variables}
    if values.get("APP_ENV") != "production" or not values.get("RESTAURANT_ID"):
        raise SystemExit("Expected an explicitly configured production restaurant.")
    completed = complete_environment(values)
    with open(args.output, "w", encoding="utf-8") as output:
        os.chmod(args.output, 0o600)
        json.dump(completed, output)
    print(json.dumps({"service": service["metadata"]["name"], "added_variables": sorted(completed.keys() - values.keys()), "removed_variables": sorted(values.keys() - completed.keys()), "total": len(completed)}))


if __name__ == "__main__":
    main()
