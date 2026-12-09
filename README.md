# second-opinion

An MCP server that lets Claude ask a small model running on this machine what it thinks.

No API key. No network. Ollama serves on localhost, the only client is `urllib`
from the standard library, and the whole server is one file.

## How it fits together

```mermaid
flowchart LR
    A[Claude Code] -->|stdio, MCP| B[server.py]
    B -->|HTTP POST to localhost:11434| C[Ollama]
    C --> D[llama3.1:8b]
    D -->|answer| C
    C -->|JSON| B
    B -->|answer, model name, seconds| A
```

Claude Code starts `server.py` as a child process and talks to it over standard
input and output. That is the whole transport. No port, no auth, no network.

## Run it

```
ollama pull llama3.1:8b

# Any Python 3.11 or newer. If `python3 --version` is older, pass the full
# path to one that is not, such as ~/.pyenv/versions/3.11.8/bin/python
python3 -m venv .venv

.venv/bin/pip install "mcp[cli]"
.venv/bin/mcp dev server.py          # poke it by hand in the Inspector
```

To register it with Claude Code:

```
claude mcp add second-opinion -s user -- \
  /absolute/path/.venv/bin/python /absolute/path/server.py
```

Python 3.11 or newer. The SDK requires it.

## What it is for

Smell detection on material you can paste into the question. Does this block of
code look wrong. Is this sentence ambiguous. Is something missing here.

Not recall. On facts, dates and definitions it is fluent and confidently wrong,
and the bigger model is worse, because its errors arrive wearing correct
technical vocabulary.

## What two tests showed

Both tests used a planted bug where the right answer was known in advance.

**Exception handling.** A `try` block catching `URLError` but not `HTTPError`.
It found the right lines. It then said `URLError` is a subclass of `HTTPError`,
which is backwards, and proposed catching `urllib.error.Error`, which is not a
name that exists. That suggested fix raises `AttributeError` only when an
exception reaches the handler, so it fails exclusively inside the error path.

**Percentile with ties.** A rank function counting only strictly smaller values,
over a signal with four possible levels. It found the right function and never
mentioned ties, which are the entire bug. Its replacement used
`sorted(values).index(v)`, which returns the first occurrence and therefore
produces the same number on every input:

```
 value  original   its fix   midrank
   0.0     0.000     0.000     0.214
  0.33     0.429     0.429     0.571
  0.67     0.714     0.714     0.786
   1.0     0.857     0.857     0.929
```

It rewrote the bug at O(n log n) instead of O(n). It also warned that the fix
would fail if the value were absent from the list, which cannot happen here,
so it flagged an impossible risk while standing on the real one.

**The failure looked the same both times.** Correct that something is wrong.
Wrong about what. A fix that is useless or actively harmful.

So I wrote here that the tool is reliably right about **where** and reliably
wrong about **why**, and that this makes it a narrow but usable instrument.

## That conclusion was wrong, and here is the measurement that killed it

Those two snippets were **two lines and six lines long**. On code that short,
pointing at the lines is close to unavoidable. The result measured the length
of the snippet, not the model.

Tested properly, on 17 real bugs taken from my own repositories and embedded in
realistic functions of about 26 lines each, with the three questions that cannot
be answered from the snippet alone removed:

```
                      llama3.2:3b    llama3.1:8b
fair cases                     14             14
found the bug                   0             3        21%
mean lines named              3.1            1.8       of ~26
random guessing would score    11%             7%
named the right line only       0              0
output in correct format      100%           100%
```

**The 3B is worse than chance.** It names three lines out of twenty six and
hits nothing. Guessing would do better.

**The 8B is about three times chance.** Real signal, and weak.

**Neither ever named the right line and only the right line.** Not once in 34
attempts.

**And both produced perfect, confident output every single time.** The format
is immaculate. A tidy `CONFIDENCE: medium` on every reply. The shape makes it
look trustworthy and the content is close to noise.

The measurement lives at
[bug-spotter](https://github.com/vaishalizilpe/bug-spotter), including the
first version of it, which reported 82% and was measuring snippet length.

**What this tool is actually good for is currently unproven.** The one thing it
was measured on, it failed. That is left standing here rather than quietly
rewritten, because a repo that only records the results that worked is not
worth reading.

## Bigger is not safer

The same question went to both models.

| | llama3.2:3b | llama3.1:8b |
|---|---|---|
| size | 2.0 GB | 4.9 GB |
| time on one knowledge question | 16.2s | 49.2s |
| failure | contradicted itself twice in one answer | invented a cause and gave it a real technical name |

The 3B said a region had drought in one bullet and heavy rain three bullets
later. Obvious once read. The 8B named a real climate pattern as a driver of a
phenomenon it does not drive. Three times the latency bought fluency, and the
error got harder to see rather than rarer.

## Design decisions

**The question travels alone.** No reasoning, no draft answer, no context. An
opinion that has already read the answer is not independent, it is agreement.

**Standard library only.** `mcp dev` builds its own environment and ignores the
venv, so every import would have to be passed with `--with`. `urllib` removes
the problem instead of managing it.

**The reply carries the model name and the elapsed seconds.** Latency is the
cost of a second opinion and it belongs next to the answer.

**The docstring says what the tool is bad at.** Most tool descriptions only say
what a tool is for. Naming the exclusion is what stops it being called on
questions it cannot help with. The description is the entire interface: the
model sees the name, the parameter type and the docstring, and nothing else.

## A bug it had, and what it taught

The first version caught `URLError` and reported every failure as "cannot reach
Ollama. Is it running?" But `HTTPError` subclasses `URLError`, so a 404 for a
model that was never pulled got reported as a dead server. Ollama was running
the whole time and said so in the response body.

A message describing the wrong cause is worse than no message, because it is
trusted. The fix catches `HTTPError` first and quotes what Ollama actually said.

## What it deliberately does not do

**No streaming.** The answer is not read while it arrives, so a long reply holds
the session for its full duration.

**No history.** Every call is independent. The local model has no idea what it
said a minute ago.

**No automatic verification.** Nothing here checks the local model's claims.
That is the caller's job, and the tool description says so.

**No second provider.** One local model. Adding a hosted one would reintroduce
the API key and the cost this was built to avoid.
