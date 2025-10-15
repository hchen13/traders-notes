---
description: "Commit changes to git with a message"
usage: "/git-commit [commit message]"
arguments:
  - name: "commit message"
    description: "The commit message to use. If not provided, will use a default message."
    required: false
---

# Git Commit

Please commit all staged changes to git using the following commit message: $ARGUMENTS

If no commit message is provided (i.e., $ARGUMENTS is empty), use the default message: "Update code"

Follow these steps:
1. Check git status to see what changes will be committed
2. Add any untracked files if needed
3. Create the commit with the specified message
4. Show the commit hash after successful commit

## Context

- Current git status: !`git status`
- Current git diff (staged and unstaged changes): !`git diff --cached HEAD 2>/dev/null || git diff --cached`
- Current branch: !`git branch --show-current`
- Recent commits: !`git log --oneline -10 2>/dev/null || echo "No commits yet"`

## Your task

Based on the above changes, create a single git commit.

Example usage:
- `/git-commit "Add new trading strategy implementation"`
- `/git-commit Fix bug in data processing`
- `/git-commit` (uses default message)