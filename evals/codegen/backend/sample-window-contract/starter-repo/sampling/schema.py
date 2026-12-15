"""Shared schema boundary for clients that send a single count field."""


def count(payload, key):
    if set(payload) != {key} or type(payload[key]) is not int or payload[key] < 1:
        raise ValueError("count")
    return payload[key]
