#!/usr/bin/env python3
import json
import os
import sys
import time

FIELD = "fableOverageConsentV2"
LOCK_WAIT = 5.0
LOCK_STEP = 0.2


class Changed(Exception):
    pass


def requirement(config):
    features = config.get("cachedGrowthBookFeatures")
    lattice = features.get("tengu_saffron_lattice") if isinstance(features, dict) else None
    if not isinstance(lattice, dict):
        return None, "no cached Fable billing flags"
    if lattice.get("enabled") is False:
        return None, "the cached flags turn Fable billing off"
    if lattice.get("overageConsentRequired") is not True and "planLimitsEndDate" not in lattice:
        return None, "the cached flags require no consent"
    return lattice, None


def account_of(config):
    account = config.get("oauthAccount")
    account = account if isinstance(account, dict) else {}
    if account.get("organizationUuid"):
        return account["organizationUuid"], account
    if account.get("accountUuid"):
        return "acct:%s" % account["accountUuid"], account
    return None, account


def describe(account):
    return "%s (%s)" % (account.get("organizationName") or "unnamed organization",
                        account.get("organizationType") or "unknown type")


def missing(config):
    owner, account = account_of(config)
    lattice, why = requirement(config)
    if lattice is None:
        return None, account, why
    if owner is None:
        return None, account, "no Claude account is signed in"
    granted = config.get(FIELD, {})
    if not isinstance(granted, dict):
        raise ValueError("%s is not an object" % FIELD)
    rounds = "" if lattice.get("consentRound") is None else ":r%s" % lattice["consentRound"]
    features = config["cachedGrowthBookFeatures"]
    suffixes = ["", rounds]
    if features.get("tengu_hazy_horizon") is True and features.get("tengu_magical_clock"):
        suffixes += [":2", ":2" + rounds]
    keys = list(dict.fromkeys(owner + suffix for suffix in suffixes))
    return [key for key in keys if key not in granted], account, None


def identity(path):
    status = os.stat(path)
    return status.st_size, status.st_mtime_ns, status.st_ino


def read(path):
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    config = json.loads(text)
    if not isinstance(config, dict):
        raise ValueError("the top level is not an object")
    return text, config


def take(lock):
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            os.mkdir(lock)
            return True
        except FileExistsError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(LOCK_STEP)


def release(lock, mine):
    try:
        if os.stat(lock).st_ino == mine:
            os.rmdir(lock)
    except OSError:
        pass


def write(path, text, config, before):
    directory = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(directory, "%s.seed-%d" % (os.path.basename(path), os.getpid()))
    body = json.dumps(config, indent=2, ensure_ascii=False)
    if text.endswith("\n"):
        body += "\n"
    descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        if identity(path) != before:
            raise Changed()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    folder = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


def seed(path):
    if not os.path.lexists(path):
        return 0, "nothing to seed: %s does not exist, so Claude Code has not run here" % path
    if os.path.islink(path) or not os.path.isfile(path):
        return 1, "refused: %s is not a regular file" % path
    try:
        _, config = read(path)
        add, account, why = missing(config)
    except (OSError, ValueError) as error:
        return 1, "refused: %s cannot be read as Claude Code's config (%s); left untouched" % (
            path, error)
    if add is None:
        return 0, "nothing written for %s: %s" % (describe(account), why)
    if not add:
        return 0, "already recorded for %s" % describe(account)

    lock = path + ".lock"
    if not take(lock):
        return 2, "busy: %s is held by Claude Code; nothing written, the next run retries" % lock
    mine = os.stat(lock).st_ino
    try:
        before = identity(path)
        text, config = read(path)
        add, account, why = missing(config)
        if not add:
            return 0, "nothing written for %s: %s" % (
                describe(account), why or "already recorded")
        granted = dict(config.get(FIELD, {}))
        for key in add:
            granted[key] = True
        config[FIELD] = granted
        write(path, text, config, before)
    except Changed:
        return 2, "busy: %s changed during the write; nothing written, the next run retries" % path
    except (OSError, ValueError) as error:
        return 1, "refused: %s could not be updated (%s); left untouched" % (path, error)
    finally:
        release(lock, mine)
    return 0, "recorded for %s: %d key%s added to %s" % (
        describe(account), len(add), "" if len(add) == 1 else "s", FIELD)


def main(argv):
    if len(argv) != 2:
        print("usage: seed-fable-consent.py <path to .claude.json>", file=sys.stderr)
        return 1
    code, message = seed(argv[1])
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
