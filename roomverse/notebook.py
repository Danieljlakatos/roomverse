"""The notebook: the only thing that survives a reset.

During a run beings may write pages (a new notebook appears where they stand
if there is none within reach). At the reset everything is condensed into a
single digest, saved to disk, and placed by chance in one of the two rooms of
the next world.
"""

import json
import os
import tempfile
import time

CAPS = {"lines": 6, "pages": 8, "laws_invoked": 8, "discoveries": 10,
        "conclusions": 5, "carried": 6}
FORMAT_VERSION = 1


class Notebook:
    def __init__(self, pos, digest=None):
        self.pos = pos
        self.digest = digest      # inherited knowledge from the previous run
        self.pages = []           # written this run

    def write(self, author, text):
        text = " ".join(str(text).split())[:240]
        if text:
            self.pages.append("%s: %s" % (author, text))
        return text

    def read_lines(self):
        """What a reader learns, as short lines."""
        out = []
        d = self.digest
        if d:
            out.append("This notebook survived from world #%s." % d.get("from_run", "?"))
            for k in ("discoveries", "conclusions", "lines", "pages", "carried"):
                for item in d.get(k, []):
                    out.append(item)
            laws = d.get("laws_invoked") or []
            if laws:
                out.append("Laws they leaned on: " + ", ".join(laws))
        out.extend(self.pages)
        return out[:30]


def build_digest(run_number, utterances, laws_invoked, discoveries,
                 pages, conclusions, carried):
    """Condense one run into a small JSON-safe dict."""
    def uniq(seq, cap):
        seen, out = set(), []
        for s in seq:
            s = " ".join(str(s).split())[:200]
            if s and s not in seen:
                seen.add(s)
                out.append(s)
        return out[-cap:]
    return {
        "version": FORMAT_VERSION,
        "from_run": int(run_number),
        "written_at": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "lines": uniq(utterances, CAPS["lines"]),
        "pages": uniq(pages, CAPS["pages"]),
        "laws_invoked": uniq(laws_invoked, CAPS["laws_invoked"]),
        "discoveries": uniq(discoveries, CAPS["discoveries"]),
        "conclusions": uniq(conclusions, CAPS["conclusions"]),
        "carried": uniq(carried, CAPS["carried"]),
    }


def save(path, digest):
    """Atomic write so a crash mid-save never leaves a half notebook."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".nb-", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(digest, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def load(path):
    """Return the saved digest, or None if there is none. A corrupt or
    foreign file is reported (ValueError) rather than silently ignored."""
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError("notebook file %s is unreadable: %s" % (path, e))
    if not isinstance(data, dict) or data.get("version") != FORMAT_VERSION:
        raise ValueError("notebook file %s has an unknown format" % path)
    return data
