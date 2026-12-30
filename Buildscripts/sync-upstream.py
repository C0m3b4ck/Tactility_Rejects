#!/usr/bin/env python3
"""Syncs this repository with the official Tactility repository.

This repository is not marked as a fork on GitHub, so GitHub offers no "Sync fork" button and no
branch protection or pull-request workflow against the official repository. This script is the
replacement: it fetches https://github.com/TactilityProject/Tactility and merges its main branch
into the current branch, then updates the submodules.

Usage:
    python3 Buildscripts/sync-upstream.py [options]

Options:
    --branch BRANCH      The official branch to sync from (default: main)
    --upstream-url URL   The official repository URL (default: https://github.com/TactilityProject/Tactility.git)
    --no-merge           Only fetch and report how far behind the current branch is
    --skip-origin        Do not merge the fork's own remote branch (origin/BRANCH) before the official one
    --push               Push the result to origin/BRANCH after a successful merge

The script merges, in order:
    1. origin/BRANCH, the fork's own remote branch, when it has commits the current branch lacks
       (edits made directly on GitHub, e.g. README changes). Skipped with --skip-origin.
    2. upstream/BRANCH, the official branch.

Local commits are never rewritten and nothing is force-pushed. When a merge conflicts, the
script first tries to resolve it on its own: a conflict where this repository only added
content (its local customisations, e.g. the size-profile gates in TactilityConfig.h and
Tactility/Kconfig) and the other side only added different content is resolved by keeping
both sides, after a structural sanity check of the result. Conflicts that are not purely
additive are never touched. Whatever remains is listed and the merge is left in progress:
resolve them, "git add" the resolved files and "git commit" to finish, or "git merge --abort"
to back out. Rerun the script afterwards to check that nothing else is missing.

Note: GitHub cannot mark an existing repository as a fork through git or its API; that is only
set when a repository is created with "Fork". The content sync this script performs is what
matters: the official commits and tags flow into this repository's branches.
"""

import argparse
import os
import re
import subprocess
import sys

DEFAULT_UPSTREAM_URL = "https://github.com/TactilityProject/Tactility.git"
UPSTREAM_REMOTE = "upstream"
ORIGIN_REMOTE = "origin"


def fail(message):
    print(f"sync-upstream: {message}", file=sys.stderr)
    sys.exit(1)


def run(args, check=True, capture=False):
    """Runs a git command in the repository root, printing its output"""
    result = subprocess.run(
        args,
        cwd=REPOSITORY_ROOT,
        text=True,
        capture_output=capture,
    )
    if check and result.returncode != 0:
        if capture:
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
        fail(f"'{' '.join(args)}' failed with exit code {result.returncode}")
    return result


def git_output(args):
    return run(args, capture=True).stdout.strip()


def find_repository_root():
    directory = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(directory, ".git")):
            return directory
        parent = os.path.dirname(directory)
        if parent == directory:
            fail("not inside a git repository")
        directory = parent


REPOSITORY_ROOT = find_repository_root()


def ensure_remote(name, url):
    """Adds the remote when missing, and repairs its URL when it points somewhere else"""
    remotes = git_output(["git", "remote"]).splitlines()
    if name not in remotes:
        run(["git", "remote", "add", name, url])
        print(f"Added remote '{name}' -> {url}")
        return
    current_url = git_output(["git", "remote", "get-url", name])
    if current_url != url:
        run(["git", "remote", "set-url", name, url])
        print(f"Updated remote '{name}' URL: {current_url} -> {url}")


def current_branch():
    branch = git_output(["git", "symbolic-ref", "--quiet", "--short", "HEAD"])
    if not branch:
        fail("detached HEAD: check out the branch to sync before running this script")
    return branch


def has_uncommitted_changes():
    status = git_output(["git", "status", "--porcelain"])
    lines = []
    for line in status.splitlines():
        # Untracked files don't affect a merge; submodule pointer changes are handled by the
        # submodule update step, not by the merge
        if line.startswith("??") or line.startswith(" m") or " (modified content" in line or " (new commits" in line:
            continue
        lines.append(line)
    return lines


def count_commits(from_ref, to_ref):
    output = git_output(["git", "rev-list", "--count", f"{from_ref}..{to_ref}"])
    return int(output) if output else 0


def common_suffix(*texts):
    """The longest suffix that all texts share"""
    shortest = min(len(text) for text in texts)
    shared = 0
    while shared < shortest:
        if len({text[-1 - shared] for text in texts}) != 1:
            break
        shared += 1
    return texts[0][len(texts[0]) - shared:] if shared else ""


def only_added_lines(base, other):
    """True when every line of 'base' appears unchanged and in order in 'other', i.e.
    'other' is 'base' with lines inserted and nothing edited or removed"""
    base_lines = base.splitlines()
    index = 0
    for line in other.splitlines():
        if index < len(base_lines) and line == base_lines[index]:
            index += 1
    return index == len(base_lines)


def merge_additive(base, ours, theirs):
    """Combines two purely additive changes to the same file.

    Returns base with both additions (theirs first, then ours) when 'ours' and 'theirs'
    each extend 'base' by appending at the end of the file or by inserting before a
    trailing block both sides still share (the "endmenu" of a Kconfig file, for example).
    Returns None when either side also changed or removed existing lines: those conflicts
    must be resolved by hand.
    """
    if ours.startswith(base) and theirs.startswith(base):
        # Both sides appended at the end of the file; base is untouched by construction
        return theirs + ours[len(base):]
    # Both sides may have inserted content before a trailing block they still share
    suffix = common_suffix(base, ours, theirs)
    if not suffix:
        return None
    base_head = base[: -len(suffix)]
    ours_head = ours[: -len(suffix)]
    theirs_head = theirs[: -len(suffix)]
    if not (ours_head.startswith(base_head) and theirs_head.startswith(base_head)):
        return None
    # The shared block can end mid-line, so verify at line level that neither side edited
    # or removed a line of base: only brand-new lines may have been added.
    if not (only_added_lines(base, ours) and only_added_lines(base, theirs)):
        return None
    return base_head + theirs_head[len(base_head):] + ours_head[len(base_head):] + suffix


def verify_resolution(path, text):
    """Sanity-checks a resolved file, so a wrong auto-resolution is never committed"""
    if "<<<<<<<" in text or ">>>>>>>" in text:
        return False
    name = os.path.basename(path)
    if path.endswith((".h", ".hpp", ".c", ".cc", ".cpp")):
        opens = len(re.findall(r"^[ \t]*#[ \t]*(?:ifdef|ifndef|if)\b", text, re.MULTILINE))
        closes = len(re.findall(r"^[ \t]*#[ \t]*endif\b", text, re.MULTILINE))
        return opens == closes
    if name == "Kconfig" or name.startswith("Kconfig"):
        for opener, closer in (("menu", "endmenu"), ("choice", "endchoice"), ("if", "endif")):
            opened = len(re.findall(rf"^[ \t]*{opener}\b", text, re.MULTILINE))
            closed = len(re.findall(rf"^[ \t]*{closer}\b", text, re.MULTILINE))
            if opened != closed:
                return False
    return True


def resolve_additive_conflict(path):
    """Resolves a conflict where both sides only added content, by keeping both sides.

    Writes the resolved file when the conflict is purely additive and the result passes
    verify_resolution. Returns False otherwise: the file keeps its conflict markers for a
    manual resolution.
    """
    stages = []
    for stage in (1, 2, 3):
        result = subprocess.run(
            ["git", "show", f":{stage}:{path}"],
            cwd=REPOSITORY_ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return False
        stages.append(result.stdout)
    base, ours, theirs = stages
    resolved = merge_additive(base, ours, theirs)
    if resolved is None or not verify_resolution(path, resolved):
        return False
    with open(os.path.join(REPOSITORY_ROOT, path), "w") as handle:
        handle.write(resolved)
    return True


def merge(remote_branch, description):
    """Merges a fetched remote branch into the current branch. Returns True when a merge happened"""
    behind = count_commits("HEAD", remote_branch)
    if behind == 0:
        print(f"{description} is already merged ({remote_branch})")
        return False
    print(f"Merging {description}: {behind} commit(s) from {remote_branch}")
    result = run(["git", "merge", "--no-edit", remote_branch], check=False)
    if result.returncode != 0:
        conflicts = git_output(["git", "diff", "--name-only", "--diff-filter=U"]).splitlines()
        resolved = [path for path in conflicts if resolve_additive_conflict(path)]
        if resolved:
            run(["git", "add", *resolved])
        unresolved = [path for path in conflicts if path not in resolved]
        if not unresolved:
            for path in resolved:
                print(f"Auto-resolved {path}: both sides only added content, kept both")
            run(["git", "commit", "--no-edit"])
            return True
        print()
        fail(
            "the merge of " + description + " has conflicts.\n"
            + (f"Auto-resolved: {', '.join(resolved)}\n" if resolved else "")
            + "Conflicting files:\n"
            + "\n".join(f"  {path}" for path in unresolved)
            + "\nResolve them, then 'git add <file>' and 'git commit' to finish the merge,\n"
            "or 'git merge --abort' to back out. Rerun this script afterwards."
        )
    return True


def update_submodules():
    print("Updating submodules")
    run(["git", "submodule", "update", "--init", "--recursive"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--branch", default="main", help="The official branch to sync from (default: main)")
    parser.add_argument("--upstream-url", default=DEFAULT_UPSTREAM_URL, help="The official repository URL")
    parser.add_argument("--no-merge", action="store_true", help="Only fetch and report how far behind the current branch is")
    parser.add_argument("--skip-origin", action="store_true", help="Do not merge the fork's own remote branch first")
    parser.add_argument("--push", action="store_true", help="Push the result to origin/<branch> after a successful merge")
    arguments = parser.parse_args()

    branch = arguments.branch
    dirty = has_uncommitted_changes()
    if dirty and not arguments.no_merge:
        print("Uncommitted changes:")
        for line in dirty:
            print(f"  {line}")
        fail("commit or stash them before syncing (or use --no-merge to only fetch)")

    ensure_remote(UPSTREAM_REMOTE, arguments.upstream_url)
    print("Fetching from upstream and origin")
    run(["git", "fetch", UPSTREAM_REMOTE, "--tags", "--prune"])
    origin_exists = ORIGIN_REMOTE in git_output(["git", "remote"]).splitlines()
    if origin_exists:
        run(["git", "fetch", ORIGIN_REMOTE, "--prune"])

    upstream_branch = f"{UPSTREAM_REMOTE}/{branch}"
    if not git_output(["git", "rev-parse", "--verify", "--quiet", upstream_branch]):
        fail(f"upstream has no branch '{branch}'")

    behind_upstream = count_commits("HEAD", upstream_branch)
    print(f"{behind_upstream} commit(s) in {upstream_branch} that HEAD lacks")
    if arguments.no_merge:
        return

    # The fork's own remote branch can carry commits made on GitHub (e.g. README edits)
    if not arguments.skip_origin and origin_exists:
        origin_branch = f"{ORIGIN_REMOTE}/{branch}"
        if git_output(["git", "rev-parse", "--verify", "--quiet", origin_branch]):
            merge(origin_branch, "the fork's own remote branch")
        else:
            print(f"origin has no branch '{branch}', skipping it")

    merge(upstream_branch, "the official repository")
    update_submodules()

    if arguments.push:
        if not origin_exists:
            fail("cannot push: there is no 'origin' remote")
        local_branch = current_branch()
        if local_branch != branch:
            print(f"Note: pushing {local_branch} to origin/{local_branch}, not to '{branch}'")
        run(["git", "push", ORIGIN_REMOTE, local_branch])
        print(f"Pushed {local_branch} to {ORIGIN_REMOTE}")

    print()
    print("Sync complete. Review the result, then push it with 'git push' (or rerun with --push).")


if __name__ == "__main__":
    main()