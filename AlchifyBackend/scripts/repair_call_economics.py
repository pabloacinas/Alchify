"""Preview by default; --apply repairs only the configured restaurant."""

import argparse
import json
import uuid

from alchify.economics.repair import repair_batch


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--after-call-id", type=int, default=0)
    parser.add_argument("--batch-id", type=uuid.UUID, default=uuid.uuid4())
    args = parser.parse_args()
    result = repair_batch(apply=args.apply, limit=args.limit,
        after_call_id=args.after_call_id, batch_id=str(args.batch_id))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
