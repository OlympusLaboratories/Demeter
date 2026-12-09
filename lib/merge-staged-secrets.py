#!/usr/bin/env python3
import glob
import importlib.machinery
import importlib.util
import os
import stat
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Refused(Exception):
    pass


def load_reader():
    pattern = os.path.join(REPO, "profiles", "*", ".claude", "scripts", "forge-token.py")
    copies = sorted(glob.glob(pattern))
    if not copies:
        raise Refused("no forge-token.py matches %s" % pattern)
    loader = importlib.machinery.SourceFileLoader("forge_token", copies[0])
    spec = importlib.util.spec_from_loader("forge_token", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def read_lines(path):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
        return handle.readlines()


def merged(reader, staged_lines, staged, current_lines, target):
    wanted = {}
    for number, line in enumerate(staged_lines, 1):
        match = reader.ASSIGNMENT.match(line)
        if not match:
            continue
        if reader.literal(match.group(2)) is None:
            raise Refused('line %d of %s sets %s in a form the token reader does not evaluate. '
                          'Write it as: export %s="<value>"'
                          % (number, staged, match.group(1), match.group(1)))
        wanted[match.group(1)] = line.rstrip("\r\n")
    out = []
    placed = set()
    for number, line in enumerate(current_lines, 1):
        match = reader.ASSIGNMENT.match(line)
        if not match or match.group(1) not in wanted:
            out.append(line)
            continue
        name = match.group(1)
        if reader.literal(match.group(2)) is None:
            raise Refused("line %d of %s sets %s in a form this merge cannot replace. Edit that line by hand"
                          % (number, target, name))
        if name not in placed:
            placed.add(name)
            out.append(wanted[name] + line[len(line.rstrip("\r\n")):])
    added = [wanted[name] for name in wanted if name not in placed]
    if added and out and not out[-1].endswith(("\n", "\r")):
        out[-1] += "\n"
    out.extend(line + "\n" for line in added)
    return wanted, "".join(out)


def write(path, text):
    descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)),
                                             prefix=".%s." % os.path.basename(path))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def merge(staged, target):
    if os.path.islink(target) or (os.path.lexists(target) and not os.path.isfile(target)):
        raise Refused("%s is not a regular file" % target)
    try:
        staged_lines = read_lines(staged)
    except FileNotFoundError:
        return "nothing to merge: %s does not exist" % staged
    exists = os.path.exists(target)
    current_lines = read_lines(target) if exists else []
    wanted, text = merged(load_reader(), staged_lines, staged, current_lines, target)
    if not wanted:
        return "nothing to merge: %s sets no names" % staged
    if exists and text == "".join(current_lines):
        if stat.S_IMODE(os.stat(target).st_mode) == 0o600:
            return "unchanged"
        os.chmod(target, 0o600)
        return "unchanged; mode set to 600"
    write(target, text)
    return "%s %s: %d name%s from %s" % ("updated" if exists else "created", target, len(wanted),
                                       "" if len(wanted) == 1 else "s", staged)


def main(argv):
    if len(argv) != 3:
        print("usage: merge-staged-secrets.py <staged secrets> <target secrets>")
        return 2
    try:
        print(merge(argv[1], argv[2]))
    except (Refused, OSError) as error:
        print("refused: %s; %s left untouched" % (error, argv[2]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
