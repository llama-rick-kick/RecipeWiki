"""Internal isolated-mode script. Read bytes from stdin and emit JSON only."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent._parser import parse
from agent.security import ExtractionLimit
from agent.settings import ExtractionLimits


def main():
    limits = ExtractionLimits(**json.loads(sys.argv[1]))
    try:
        data = parse(sys.stdin.buffer.read(limits.html_bytes + 1), limits)
        output = json.dumps(data, ensure_ascii=False).encode("utf8")
        if len(output) > 4 * 1024 * 1024:
            raise ExtractionLimit("result size limit exceeded")
    except ExtractionLimit as exc:
        output = json.dumps(dict(recipes=[], warnings=[str(exc)])).encode()
    except (ValueError, RecursionError, OverflowError):
        output = b'{"recipes":[],"warnings":["invalid or unsupported page content"]}'
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
