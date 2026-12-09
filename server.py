"""A second opinion from a model running on this machine.

One tool. It asks a small local model the same question, independently, and
hands the answer back.

Nothing here needs an API key or a network. Ollama serves on localhost and the
only client is urllib from the standard library, so the Inspector does not need
any extra packages passed to it.
"""
import json
import time
import urllib.error
import urllib.request

from mcp.server import MCPServer

MODEL = "llama3.1:8b"
OLLAMA = "http://localhost:11434/api/generate"
TIMEOUT = 60

mcp = MCPServer("second-opinion")


def ask_local(question: str):
    """Send the question to Ollama and return its answer and how long it took.

    The question goes over on its own. No reasoning, no draft answer, no
    context. An opinion that has already seen the answer is not independent,
    it is agreement.
    """
    payload = json.dumps({
        "model": MODEL,
        "prompt": question,
        "stream": False,
    }).encode()
    request = urllib.request.Request(
        OLLAMA, data=payload, headers={"Content-Type": "application/json"}
    )
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = json.load(response)
    return body["response"].strip(), time.monotonic() - started


# Everything below the def line is read by the model and nothing else.
# The name, the parameter type, and this docstring are the entire interface.
# If the tool never gets called, the docstring is wrong, not the code.
@mcp.tool()
def second_opinion(question: str) -> str:
    """Ask a small local model to look at something independently, and return what it said.

    Use it as a smell detector on material you can paste into the question.
    Does this block of code look wrong. Is this sentence ambiguous. Is
    something missing here. It is good at noticing that something is off.

    Do not use it for recall. On facts, dates and definitions it is fluent and
    confidently wrong, and the larger model is worse because its errors wear
    correct technical vocabulary.

    Measured on a planted bug: it found the right lines, stated the mechanism
    exactly backwards, and proposed a fix naming an attribute that does not
    exist. That is the shape to expect.

    So treat the location as informative and the explanation as unreliable.
    Verify anything it claims before acting on it, and never quote it as a
    source. Disagreement means look again, not that it is right.

    It never sees your reasoning, so it is independent rather than agreeable.
    Takes ten to sixty seconds.
    """
    try:
        answer, seconds = ask_local(question)
    except TimeoutError:
        return f"No answer: {MODEL} did not respond within {TIMEOUT}s."
    except urllib.error.HTTPError as exc:
        # HTTPError subclasses URLError, so it has to be caught first or a 404
        # gets reported as a dead server. Ollama puts the real cause in the
        # body, and a 404 here almost always means the model was never pulled.
        detail = exc.read().decode(errors="replace").strip()
        return f"No answer: Ollama returned HTTP {exc.code}. {detail}"
    except urllib.error.URLError as exc:
        return f"No answer: cannot reach Ollama at {OLLAMA} ({exc.reason}). Is it running?"
    return f"{MODEL}, answered in {seconds:.1f}s:\n\n{answer}"


if __name__ == "__main__":
    mcp.run()
