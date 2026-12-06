"""Authoring helper: writes evals/eval_set.jsonl. Edit here, re-run, commit both.

Fields: q, doc (expected source document), must (answer must contain ANY of these, case-insensitive),
answerable (false = the assistant should refuse). Every 3rd item is 'dev', the rest 'test'; the refusal
threshold is tuned on dev only so test numbers are not self-graded.
"""
import json
A = [
 # getting a repository
 ("How do I start tracking an existing project folder with Git?", "getting-a-repository", ["git init"]),
 ("How do I download a copy of a repository from GitHub?", "getting-a-repository", ["git clone"]),
 ("Can I clone a repo into a folder with a different name?", "getting-a-repository", ["git clone https://github.com/libgit2/libgit2 mylibgit"]),
 ("What does git init create in my directory?", "getting-a-repository", [".git"]),
 # recording changes
 ("How do I see which files have changed or are untracked?", "recording-changes", ["git status"]),
 ("How do I start tracking a new file?", "recording-changes", ["git add"]),
 ("How do I stop Git from tracking build files or logs?", "recording-changes", [".gitignore"]),
 ("What is the difference between git diff and git diff --staged?", "recording-changes", ["--staged", "--cached"]),
 ("How do I commit my staged changes with a message?", "recording-changes", ["git commit -m"]),
 ("How can I skip the staging area when committing?", "recording-changes", ["git commit -a"]),
 ("How do I remove a file from Git and from my disk?", "recording-changes", ["git rm"]),
 ("How do I keep a file on disk but stop Git tracking it?", "recording-changes", ["--cached"]),
 ("How do I rename a file in Git?", "recording-changes", ["git mv"]),
 ("How do I get a compact version of git status?", "recording-changes", ["git status -s", "--short"]),
 ("What do the two columns in short status output mean?", "recording-changes", ["left-hand column", "right-hand column", "two columns"]),
 ("How do I see what I have staged for the next commit?", "recording-changes", ["git diff --staged", "git diff --cached"]),
 ("How do I write a commit message in my editor instead of the command line?", "recording-changes", ["git commit"]),
 # viewing history
 ("How do I see the commit history?", "viewing-history", ["git log"]),
 ("How do I see the changes introduced in each commit in the log?", "viewing-history", ["-p", "--patch"]),
 ("How do I see a summary of how many lines changed per commit?", "viewing-history", ["--stat"]),
 ("How do I show each commit on one line?", "viewing-history", ["--oneline", "format:"]),
 ("How do I draw the branch graph in the log?", "viewing-history", ["--graph"]),
 ("How can I limit git log to the last two commits?", "viewing-history", ["-2", "git log -<n>"]),
 ("How do I show commits from the last two weeks?", "viewing-history", ["--since"]),
 ("How do I filter the log by author?", "viewing-history", ["--author"]),
 ("How do I search commits by a string in the code changes?", "viewing-history", ["-S"]),
 ("How do I only see commits that touched a certain file or directory?", "viewing-history", ["git log --", "path"]),
 # undoing
 ("I forgot to add a file to my last commit. How do I fix it?", "undoing", ["--amend"]),
 ("How do I change my last commit message?", "undoing", ["--amend"]),
 ("How do I unstage a file I added by mistake?", "undoing", ["git reset HEAD", "git restore --staged"]),
 ("How do I throw away my changes to a modified file?", "undoing", ["git checkout --", "git restore"]),
 ("Is discarding changes to a file reversible?", "undoing", ["dangerous", "can't", "cannot", "lose"]),
 # remotes
 ("How do I list my remote repositories?", "remotes", ["git remote"]),
 ("How do I add a new remote?", "remotes", ["git remote add"]),
 ("What is the difference between git fetch and git pull?", "remotes", ["git fetch", "git pull"]),
 ("How do I push my master branch to origin?", "remotes", ["git push origin master"]),
 ("How do I see more detail about a remote?", "remotes", ["git remote show"]),
 ("How do I rename a remote?", "remotes", ["git remote rename"]),
 ("How do I remove a remote?", "remotes", ["git remote remove", "git remote rm"]),
 # tagging
 ("How do I list the tags in my repository?", "tagging", ["git tag"]),
 ("How do I create an annotated tag?", "tagging", ["git tag -a"]),
 ("What is a lightweight tag?", "tagging", ["lightweight"]),
 ("How do I tag an older commit?", "tagging", ["git tag -a v1.2 9fceb02", "checksum"]),
 ("Do tags get pushed automatically with git push?", "tagging", ["git push origin <tagname>", "--tags", "does not transfer tags", "doesn't transfer tags"]),
 ("How do I delete a tag locally?", "tagging", ["git tag -d"]),
 ("How do I check out a tag?", "tagging", ["git checkout"]),
 # aliases
 ("How do I create a shortcut for a Git command?", "aliases", ["git config --global alias"]),
 ("How do I make 'git unstage' a command?", "aliases", ["alias.unstage"]),
 # branching and merging
 ("How do I create a new branch?", "basic-branching-and-merging", ["git branch", "git checkout -b"]),
 ("How do I create a branch and switch to it in one step?", "basic-branching-and-merging", ["git checkout -b", "git switch -c"]),
 ("How do I merge a branch into master?", "basic-branching-and-merging", ["git merge"]),
 ("What is a fast-forward merge?", "basic-branching-and-merging", ["fast-forward"]),
 ("How do I delete a branch after merging it?", "basic-branching-and-merging", ["git branch -d"]),
 ("What do I do when a merge has conflicts?", "basic-branching-and-merging", ["<<<<<<<", "conflict"]),
 ("How do I see which files are unmerged after a conflict?", "basic-branching-and-merging", ["git status"]),
 # branch management
 ("How do I list all my branches?", "branch-management", ["git branch"]),
 ("How do I see the last commit on each branch?", "branch-management", ["git branch -v"]),
 ("How do I see which branches are already merged?", "branch-management", ["--merged"]),
 ("How do I force delete a branch with unmerged work?", "branch-management", ["-D"]),
 ("How do I rename a branch?", "branch-management", ["git branch --move", "git branch -m"]),
 # remote branches
 ("How do I push a branch to the remote?", "remote-branches", ["git push origin"]),
 ("How do I set up a local branch to track a remote branch?", "remote-branches", ["--set-upstream-to", "git checkout --track", "-u"]),
 ("How do I delete a branch on the remote server?", "remote-branches", ["--delete"]),
 ("Can I see how far my branch is ahead or behind its upstream?", "remote-branches", ["ahead", "behind"]),
 # stash
 ("I need to switch branches but I'm not ready to commit. What do I do?", "stashing-cleaning", ["git stash"]),
 ("How do I bring back my stashed work?", "stashing-cleaning", ["git stash apply", "git stash pop"]),
 ("How do I list my stashes?", "stashing-cleaning", ["git stash list"]),
 ("How do I stash untracked files too?", "stashing-cleaning", ["--include-untracked", "-u"]),
 ("How do I turn a stash into a new branch?", "stashing-cleaning", ["git stash branch"]),
 ("How do I delete untracked files from my working directory?", "stashing-cleaning", ["git clean"]),
]
U = [  # out of scope or not in this doc set: the right behaviour is to refuse
 "How do I rebase my branch interactively and squash commits?",
 "How do I set up GitHub Actions to run tests on push?",
 "What does GitHub Copilot cost per month?",
 "How do I reset my GitHub password?",
 "How do I use git bisect to find a bad commit?",
 "How do I add a submodule to my project?",
 "How do I sign my commits with GPG?",
 "What is the best pizza topping?",
 "How do I install Docker on Ubuntu?",
 "How do I configure SSH keys for GitHub?",
 "How do I cherry-pick a commit from another branch?",
 "How do I recover a deleted commit using reflog?",
 "How do I write a Python decorator?",
 "How do I set up a Git server with gitolite?",
 "Can you recommend a good IDE for JavaScript?",
 "How do I create a pull request on GitLab?",
]
rows = []
for i, (q, doc, must) in enumerate(A):
    rows.append({"q": q, "doc": doc, "must": must, "answerable": True, "split": "dev" if i % 3 == 0 else "test"})
for i, q in enumerate(U):
    rows.append({"q": q, "doc": None, "must": [], "answerable": False, "split": "dev" if i % 3 == 0 else "test"})
with open("evals/eval_set.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print(len(A), "answerable +", len(U), "unanswerable =", len(rows))
