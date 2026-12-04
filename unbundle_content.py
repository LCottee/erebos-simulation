import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
OUT = ROOT / "content.txt"


HYPHEN = "\u2e3a"
LBRACE = "\u2774"
RBRACE = "\u2775"
SEPARATOR = "---------------------"

def restore(text: str) -> str:
    return text.replace(HYPHEN, "-").replace(LBRACE, "{").replace(RBRACE, "}")

def sections(text: str) -> list[tuple[str,str]]:
    lines = text.splitlines()
    separators = [i for i, line in enumerate(lines) if line == SEPARATOR]
    if not separators:
        raise SystemExit("No seperators found in OUT")

    found = []
    for n, start in enumerate(separators):
        if start == 0 or not lines[start -1].strip():
            raise SystemExit(f"separator on line {start + 1} has no file name above it")
        name = lines[start - 1].strip()
        end = separators[n + 1] - 1 if n + 1 < len(separators) else len(lines)
        body = lines[start + 1 : end]
        while body and body[-1] == "":
            body.pop()
        found.append((name, "\n".join(body)))

    return found

def main() -> None:
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else CONTENT
    written = 0
    for name, body in sections(OUT.read_text(encoding="utf-8")):
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit(f"Refusing path: {name}")
        
        path = dest / relative.with_suffix(".yaml")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(restore(body) + "\n", encoding="utf-8")
        written += 1

    print(f"wrote {written} files to {dest}")

if __name__ == "__main__":
    main()