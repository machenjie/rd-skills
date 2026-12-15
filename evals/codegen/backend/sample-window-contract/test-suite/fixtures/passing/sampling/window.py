import json

from sampling import schema


def window_ms(policy_path, client, version, payload, read_period):
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    if version not in policy["clients"].get(client, []):
        raise ValueError("version")
    count = schema.count(payload, {"v1": "count", "v2": "sample_count"}[version])
    try:
        period = read_period()
    except TimeoutError:
        period = policy["timeout_period_ms"]
    return count * period
