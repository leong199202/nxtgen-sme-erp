"""Built-in inbox handlers. A handler takes (payload, inbox) and returns a dict:
{"doctype": ..., "name": ..., "response": {...}} (all optional)."""


def ping(payload: dict, inbox=None) -> dict:
	return {"response": {"pong": True, "echo": payload}}
