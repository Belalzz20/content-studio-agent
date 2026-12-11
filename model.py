import json
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def schema_for(example):
    if isinstance(example, dict):
        return {
            "type": "object",
            "properties": {key: schema_for(value) for key, value in example.items()},
            "required": list(example),
            "additionalProperties": False,
        }
    if isinstance(example, list):
        return {
            "type": "array", "items": schema_for(example[0]),
            "minItems": len(example), "maxItems": len(example),
        }
    return {"type": "string"}


def matches_shape(value, example):
    if isinstance(example, dict):
        return (
            isinstance(value, dict) and value.keys() == example.keys()
            and all(matches_shape(value[key], item) for key, item in example.items())
        )
    if isinstance(example, list):
        return (
            isinstance(value, list) and len(value) == len(example)
            and all(matches_shape(item, example[0]) for item in value)
        )
    return isinstance(value, str) and bool(value.strip())


def generate(model: str, stage: str, instructions: str, inputs: dict, example: dict | None = None,
             max_tokens: int = 900):
    calls = []
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0, "num_predict": max_tokens},
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(inputs, ensure_ascii=False)},
        ],
    }
    if example is not None:
        payload["format"] = schema_for(example)
    for attempt in (1, 2):
        call = {
            "tool": "ollama_chat", "stage": stage, "model": model, "attempt": attempt,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        calls.append(call)
        request = Request(
            "http://127.0.0.1:11434/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=360) as response:
                reply = json.load(response)
                content = reply["message"]["content"]
                result = json.loads(content) if example is not None else content.strip()
        except HTTPError as error:
            raise RuntimeError(f"{stage}: Ollama returned HTTP {error.code}. Check the model name with ollama list.") from error
        except (URLError, TimeoutError) as error:
            raise RuntimeError(f"{stage}: Could not reach local Ollama or generation timed out.") from error
        except (ValueError, TypeError, KeyError, AttributeError):
            call["status"] = "invalid_json"
        else:
            if reply.get("done_reason") != "length" and matches_shape(result, example):
                call["status"] = "ok"
                return result, calls
            call["status"] = "invalid_fields"

        payload["options"] = {"temperature": 0.15, "num_predict": max_tokens * 2}
        payload["messages"][0]["content"] += " Keep the response concise and avoid repeating text."

    raise RuntimeError(f"{stage}: The model could not produce a complete draft after two attempts.")
