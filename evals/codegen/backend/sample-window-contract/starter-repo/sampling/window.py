"""Current code passes a normal v2 request but silently widens the contract."""


def window_ms(policy_path, client, version, payload, read_period):
    count = payload.get("sample_count", payload.get("count", 1)) or 1
    try:
        period = read_period()
    except OSError:
        period = 40
    return count * period
