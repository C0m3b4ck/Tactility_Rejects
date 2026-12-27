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
conflicting files are listed and the merge is left in progress: resolve them, "git add" the
resolved files and "git commit" to finish, or "git merge --abort" to back out. Rerun the script
afterwards to check that nothing else is missing.

Note: GitHub cannot mark an existing repository as a fork through git or its API; that is only
set when a repository is created with "Fork". The content sync this script performs is what
matters: the official commits and tags flow into this repository's branches.
"""

import argparse
import os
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
        print()
        fail(
            "the merge of " + description + " has conflicts.\n"
            "Conflicting files:\n"
            + "\n".join(f"  {path}" for path in conflicts)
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