import sys, zipfile
from pathlib import Path
with zipfile.ZipFile("out/edge.zip","w",zipfile.ZIP_DEFLATED) as z:
    z.write("voice.py")
    for root in map(Path,sys.argv[1:]):
        for file in sorted(root.rglob("*")):
            path=file.relative_to(root)
            if set(path.parts)&{"test","tests","idlelib","tkinter","ensurepip","__pycache__","bin","lib-dynload"}:continue
            if file.is_file() and (file.suffix in (".py",".pem",".json",".txt") or "license" in str(path).lower() or file.name=="METADATA"):
                z.write(file,str(path))
