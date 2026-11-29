import importlib.util
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
out = zipfile.ZipFile(ROOT / "demo/public/py/site.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9)


def add(base: pathlib.Path, name: str) -> None:
    for p in sorted(base.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".pem", ""):
            out.write(p, f"{name}/{p.relative_to(base).as_posix()}")


add(ROOT / "agent/src/kopru", "kopru")
add(ROOT / "agent/fake_sandbox", "fake_sandbox")
for mod in ("httpx", "httpcore", "anyio", "sniffio", "h11", "idna", "certifi"):
    spec = importlib.util.find_spec(mod)
    if spec:
        add(pathlib.Path(spec.origin).parent, mod)
out.write(ROOT / "demo/py/harness.py", "harness.py")
for name in ("scorecard.py", "reliability.py"):
    out.write(ROOT / "agent/evals" / name, name)
out.close()
