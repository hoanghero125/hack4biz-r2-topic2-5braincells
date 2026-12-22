"""Writes docs/requirements/use-cases.md from the Word file, which is the master of the use cases and user stories.
The closing table, which names the tests of each story, is kept as it stands in use-cases.md.
Run from the repository root:
  uv run --no-project --with pypandoc-binary python docs/requirements/to_markdown.py docs/requirements/REVIA-use-cases-v<version>.docx"""
import re, sys
from pathlib import Path
import pypandoc

src, out = Path(sys.argv[1]), Path("docs/requirements/use-cases.md")
version = re.search(r"-v([\d.]+)\.docx$", src.name)[1]
tests = out.read_text(encoding="utf-8")
tests = tests[tests.index("## Story summary and state today"):]
text = pypandoc.convert_file(str(src), "gfm-raw_html", extra_args=["--wrap=none"])
text = text[text.index("# Find a use case"):text.index("# Story index")]      # the cover and the index stay in Word
text = re.sub(r"^\| \*\*(UC-\d\d)\*\*( \|.*)\| \[\d+\]\((#uc-.*?)\) \|$", r"| [**\1**](\3)\2|", text, flags=re.M)
text = text.replace(" **Page** |", "", 1).replace("|----|----|----|----|----|", "|----|----|----|----|", 1)
text, n = re.subn(r" The story index begins on page .*?\.$", " The [last table](#story-summary-and-state-today) names the tests of each story.", text, flags=re.M)
assert n == 1 and "](#uc-13-" in text
text = re.sub(r"^(#+ )", r"#\1", text, flags=re.M)
head = f"""# Use cases and user stories, version {version}

Deliverable 4. The master is the Word file [{src.name}]({src.name}); this page carries its text, and the [traceability matrix](rtm.md) links each story to the case and the tests.
"""
out.write_text(f"{head}\n{text.rstrip()}\n\n{tests}", encoding="utf-8")
print(f"{out}: {text.count('**AC-')} acceptance criteria, {len(set(re.findall(r'^### (US-[0-9]+)', text, flags=re.M)))} stories")
