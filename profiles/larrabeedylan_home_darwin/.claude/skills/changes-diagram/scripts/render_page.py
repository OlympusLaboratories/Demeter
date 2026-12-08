"""Inject build_changes_graph.py JSON into template.html. Usage: render_page.py <graph.json> <template.html> <out.html> [--title TEXT]"""
import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)),
                                "..", "..", "..", "scripts"))
import pagekit

parser = argparse.ArgumentParser(prog="render_page.py")
parser.add_argument("data")
parser.add_argument("template")
parser.add_argument("out")
parser.add_argument("--title", default="")
args = parser.parse_args()

payload = Path(args.data).read_text(encoding="utf-8").replace("</", "<\\/")
page = (Path(args.template).read_text(encoding="utf-8")
        .replace("/*PAGE_TOKENS*/", pagekit.shell_css())
        .replace("<!--PAGE_BAR-->", pagekit.bar("diagram"))
        .replace("/*MR_DATA*/", payload))
if args.title:
    page = re.sub(r"<title>.*?</title>", lambda _: "<title>%s</title>"
                  % pagekit.escape(args.title), page, count=1)
Path(args.out).write_text(page, encoding="utf-8")
