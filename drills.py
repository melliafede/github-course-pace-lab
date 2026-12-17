#!/usr/bin/env python3
"""Git drills for pace-lab. Needs only Python 3.9+ and Git.

  python drills.py list          all scenarios and your progress
  python drills.py start 5       build scenario 5 in a fresh folder
  python drills.py check         check the scenario you started last
  python drills.py hint          show one more hint
  python drills.py solution      show the commands
  python drills.py next          start the first one you haven't passed
  python drills.py exam          five random scenarios, no hints

Scenarios are built in ../pace-lab-drills, next to this repository.
Your real pace-lab repository is never touched.
"""
import json
import os
import random
import shutil
import stat
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "pace-lab-drills"
STATE = BASE / "progress.json"
PY = "python" if os.name == "nt" else "python3"
DRILLS = []

PACE = '''def pace(km, minutes):
    """Return the pace as m:ss per km."""
    seconds = round(minutes * 60 / km)
    return f"{seconds // 60}:{seconds % 60:02d} /km"


def finish(km, seconds_per_km):
    """Return the finish time as h:mm:ss."""
    total = round(km * seconds_per_km)
    return f"{total // 3600}:{total % 3600 // 60:02d}:{total % 60:02d}"


if __name__ == "__main__":
    print(pace(10, 50))
'''
TEST = '''import unittest

from pace import finish, pace


class PaceTest(unittest.TestCase):
    def test_pace(self):
        self.assertEqual(pace(10, 50), "5:00 /km")
        self.assertEqual(pace(42.2, 210), "4:59 /km")

    def test_finish(self):
        self.assertEqual(finish(10, 300), "0:50:00")
'''
SPLITS = '''from pace import pace


def splits(km, minutes):
    """Return one pace per kilometre."""
    return [pace(km, minutes)] * int(km)
'''
README = "# pace-lab\n\nA small running pace calculator.\n"
IGNORE = "__pycache__/\n"
DEMO = "    print(pace(10, 50))\n"


class Repo:
    """A practice repository plus small helpers to drive Git."""

    clock = 0

    def __init__(self, path):
        self.path = Path(path)

    def run(self, *args, env=None):
        full = {**os.environ, "LC_ALL": "C", "GIT_EDITOR": "true", **(env or {})}
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            full.pop(name, None)
        return subprocess.run(["git", *args], cwd=self.path, env=full, text=True,
                              encoding="utf-8", errors="replace", capture_output=True)

    def git(self, *args):
        """Run Git while building a scenario; stop on any error."""
        Repo.clock += 60
        when = f"{1767258000 + Repo.clock} +0000"
        env = {"GIT_AUTHOR_NAME": "Drill Builder", "GIT_AUTHOR_EMAIL": "drills@example.com",
               "GIT_COMMITTER_NAME": "Drill Builder", "GIT_COMMITTER_EMAIL": "drills@example.com",
               "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
        done = self.run("-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
                        "-c", "core.autocrlf=false", *args, env=env)
        if done.returncode:
            sys.exit(f"Building the scenario failed: git {' '.join(args)}\n{done.stderr}")
        return done.stdout.strip()

    def ask(self, *args):
        """Run Git while checking; empty text on error."""
        done = self.run(*args)
        return done.stdout.strip() if done.returncode == 0 else ""

    def ok(self, *args):
        return self.run(*args).returncode == 0

    def write(self, name, text):
        file = self.path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        with open(file, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)

    def read(self, name):
        file = self.path / name
        return file.read_text(encoding="utf-8") if file.exists() else ""

    def sub(self, name, old, new):
        self.write(name, self.read(name).replace(old, new))

    def commit(self, message, **files):
        """Commit; files are given as pace_py='...' for pace.py."""
        for name, text in files.items():
            self.write(FILES.get(name, name), text)
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def rev(self, name):
        return self.ask("rev-parse", "--verify", "-q", name + "^{commit}")

    def count(self, span):
        return int(self.ask("rev-list", "--count", span) or -1)

    def show(self, rev, name):
        done = self.run("show", f"{rev}:{name}")
        return done.stdout if done.returncode == 0 else ""

    def branch(self):
        return self.ask("branch", "--show-current")

    def clean(self):
        done = self.run("status", "--porcelain")
        return done.returncode == 0 and not done.stdout.strip()

    def subjects(self, span):
        return self.ask("log", "--format=%s", span).splitlines()

    def parents(self, rev):
        return len(self.ask("log", "-1", "--format=%P", rev).split())

    def tracked(self, name, rev="HEAD"):
        return bool(self.ask("ls-tree", "-r", "--name-only", rev, "--", name))

    def ignored(self, name):
        return self.ok("check-ignore", "-q", "--no-index", name)

    def linear(self, span):
        return not self.ask("rev-list", "--merges", span)


FILES = {"pace_py": "pace.py", "test_py": "test_pace.py", "readme": "README.md",
         "ignore": ".gitignore", "splits_py": "splits.py"}


def fresh(folder, remote=True):
    """Create folder/work with the pace-lab starting point and a local 'origin'."""
    work = folder / "work"
    work.mkdir(parents=True)
    r = Repo(work)
    r.git("init", "-q")
    r.git("symbolic-ref", "HEAD", "refs/heads/main")
    r.git("config", "core.autocrlf", "false")
    r.commit("Add README", readme=README, ignore=IGNORE)
    r.commit("Add pace calculator", pace_py=PACE)
    r.commit("Add tests", test_py=TEST)
    if remote:
        r.git("init", "-q", "--bare", "../origin.git")
        r.git("--git-dir=../origin.git", "symbolic-ref", "HEAD", "refs/heads/main")
        r.git("remote", "add", "origin", (folder / "origin.git").as_posix())
        r.git("push", "-q", "-u", "origin", "main")
    return r


def drill(slug, title, level, features, story, goals, hints, solution):
    def add(cls):
        DRILLS.append({"slug": slug, "title": title, "level": level, "features": features,
                       "story": story, "goals": goals, "hints": hints,
                       "solution": solution, "cls": cls})
        return cls
    return add


# ---------------------------------------------------------------- Everyday work

@drill("partial-commit", "Two changes, two commits", "Everyday work", "add -p, diff --staged",
       "You fixed a docstring and, in the same file, changed the demo at the bottom. They are unrelated, "
       "and you only noticed when you were about to commit.",
       ["Make two commits, one for each change in pace.py", "Leave nothing uncommitted"],
       ["git add can stage part of a file. Look for its patch option.",
        "git add -p shows one hunk at a time: y stages it, n skips it. Check with git diff --staged."],
       ["git add -p pace.py      # y for the first hunk, n for the second",
        'git commit -m "Clarify pace docstring"',
        'git commit -am "Use a half marathon in the demo"'])
class _:
    def setup(r):
        base = r.rev("HEAD")
        r.sub("pace.py", "Return the pace as m:ss per km.", "Return the average pace as 'm:ss /km'.")
        r.sub("pace.py", DEMO, "    print(pace(21.1, 105))\n")
        return {"base": base, "final": r.read("pace.py")}

    def check(r, f):
        yield r.count(f["base"] + "..HEAD") == 2, "there are exactly two new commits"
        yield r.show("HEAD", "pace.py") == f["final"], "both changes are committed"
        mid = r.show("HEAD~1", "pace.py")
        yield ("average pace" in mid) != ("21.1" in mid), "the first commit holds only one of the changes"
        yield r.clean(), "nothing is left uncommitted"


@drill("amend", "Fix the last commit", "Everyday work", "commit --amend",
       "You just committed, not pushed. The message has a typo and you forgot to include splits.py.",
       ["Correct the typo in the last commit's message", "Put splits.py in that same commit",
        "Don't create an extra commit"],
       ["The last commit can be replaced by a corrected one.",
        "Stage the missing file first, then git commit --amend."],
       ["git add splits.py", 'git commit --amend -m "Add kilometre splits"'])
class _:
    def setup(r):
        r.commit("Add kilometre spltis", readme=README + "\nShows splits too.\n")
        r.write("splits.py", SPLITS)
        return {"n": r.count("HEAD")}

    def check(r, f):
        yield r.count("HEAD") == f["n"], "the number of commits hasn't changed"
        yield r.tracked("splits.py"), "splits.py is in the last commit"
        yield "splits" in r.subjects("-1")[0] and "spltis" not in r.subjects("-1")[0], "the message is spelled correctly"
        yield "Shows splits" in r.show("HEAD", "README.md"), "the README change is still there"


@drill("unstage-secret", "Almost committed a secret", "Everyday work", "restore --staged, .gitignore",
       "You ran git add . and it staged .env, which holds an API key. You haven't committed yet.",
       ["Commit the README change without .env", "Keep .env on disk", "Make Git ignore .env from now on"],
       ["git status tells you the command that unstages a file.",
        "git restore --staged .env, then add .env to .gitignore."],
       ["git restore --staged .env", 'echo ".env" >> .gitignore', "git add .gitignore README.md",
        'git commit -m "Document the API"'])
class _:
    def setup(r):
        r.write(".env", "API_KEY=not-a-real-key\n")
        r.write("README.md", README + "\nReads its key from .env.\n")
        r.git("add", ".")
        return {"base": r.rev("HEAD")}

    def check(r, f):
        yield r.count(f["base"] + "..HEAD") >= 1 and "Reads its key" in r.show("HEAD", "README.md"), "the README change is committed"
        yield not r.ask("log", "--all", "--format=%h", "--", ".env"), ".env is in no commit"
        yield (r.path / ".env").exists(), ".env is still on disk"
        yield r.ignored(".env") and r.tracked(".gitignore"), ".env is ignored"
        yield r.clean(), "nothing is left uncommitted"


@drill("untrack", "Stop tracking a file", "Everyday work", "rm --cached",
       "run.log was committed long ago. Adding it to .gitignore did nothing, because Git keeps tracking "
       "files it already knows.",
       ["Stop tracking run.log", "Keep the file on disk", "Ignore it, and commit the result"],
       ["You want to remove it from Git's index, not from your disk.", "git rm --cached run.log"],
       ["git rm --cached run.log", 'echo "run.log" >> .gitignore', "git add .gitignore",
        'git commit -m "Stop tracking run.log"'])
class _:
    def setup(r):
        r.write("run.log", "started\n")
        r.commit("Add log")
        r.write("run.log", "started\nran 10 km\n")
        return {}

    def check(r, f):
        yield not r.tracked("run.log"), "run.log is no longer tracked"
        yield (r.path / "run.log").exists(), "run.log is still on disk"
        yield r.ignored("run.log"), "run.log is ignored"
        yield r.clean(), "nothing is left uncommitted"


@drill("old-version", "Bring back one old file", "Everyday work", "restore --source, tag",
       "pace.py was rewritten badly two commits ago. The README was improved since then and must stay. "
       "The tag good marks the last version that worked.",
       ["Make pace.py identical to the version at the tag good", "Keep the current README",
        "Record it as a new commit on top"],
       ["You don't need to move the branch. Only one file has to change.",
        "git restore accepts --source=<tag or commit>."],
       ["git restore --source=good pace.py", 'git commit -am "Restore working pace.py"'])
class _:
    def setup(r):
        r.git("tag", "good")
        r.commit("Rewrite pace", pace_py="def pace(km, minutes):\n    return minutes / km\n")
        tip = r.commit("Improve README", readme=README + "\nRun it with Python 3.\n")
        return {"tip": tip}

    def check(r, f):
        yield r.show("HEAD", "pace.py") == r.show("good", "pace.py"), "pace.py matches the version at good"
        yield "Python 3" in r.show("HEAD", "README.md"), "the newer README is kept"
        yield r.ok("merge-base", "--is-ancestor", f["tip"], "HEAD") and r.rev("HEAD") != f["tip"], "it's a new commit on top of the old history"
        yield r.clean(), "nothing is left uncommitted"


@drill("clean", "Sweep up generated files", "Everyday work", "clean",
       "An experiment left temporary files and an out folder everywhere. They are untracked. "
       "Your ignored .env must survive.",
       ["Delete the untracked files and folders", "Keep .env"],
       ["There is a Git command for this. Always do its dry run first.",
        "git clean -n -d shows what would go. Adding -x would take ignored files too, so don't."],
       ["git clean -n -d", "git clean -f -d"])
class _:
    def setup(r):
        r.commit("Ignore .env", ignore=IGNORE + ".env\n")
        r.write(".env", "API_KEY=not-a-real-key\n")
        for name in ("tmp-1.txt", "tmp-2.txt", "out/a.csv", "out/b.csv"):
            r.write(name, "x\n")
        return {"tip": r.rev("HEAD")}

    def check(r, f):
        yield not (r.path / "tmp-1.txt").exists() and not (r.path / "out").exists(), "the temporary files are gone"
        yield (r.path / ".env").exists(), ".env survived"
        yield r.clean() and r.rev("HEAD") == f["tip"], "the repository is clean and no commit was needed"


# ---------------------------------------------------------------- Branches

@drill("wrong-branch", "Committed to main by mistake", "Branches", "branch, reset --hard",
       "You made two commits on main that should have been on a branch called splits. Nothing is pushed.",
       ["Create the branch splits containing both commits", "Put main back exactly where origin/main is"],
       ["A branch is only a name for a commit. Give the current commit a second name first.",
        "git branch splits, and then move main back with git reset --hard origin/main."],
       ["git branch splits", "git reset --hard origin/main", "git switch splits"])
class _:
    def setup(r):
        r.commit("Add splits", splits_py=SPLITS)
        return {"tip": r.commit("Document splits", readme=README + "\nShows splits.\n"), "main": r.rev("origin/main")}

    def check(r, f):
        yield r.rev("splits") == f["tip"], "splits has both commits"
        yield r.rev("main") == f["main"], "main is back at origin/main"
        yield r.clean(), "nothing is left uncommitted"


@drill("merge-commit", "Keep a visible merge", "Branches", "merge --no-ff, branch -d",
       "The branch splits is finished. This team wants to see in the history where each feature came in, "
       "so a fast-forward isn't acceptable.",
       ["Merge splits into main with a merge commit", "Delete the branch afterwards"],
       ["By default Git just moves main forward when it can. An option turns that off.",
        "git merge --no-ff splits, run from main."],
       ["git switch main", 'git merge --no-ff splits -m "Merge splits"', "git branch -d splits"])
class _:
    def setup(r):
        main = r.rev("main")
        r.git("switch", "-q", "-c", "splits")
        r.commit("Add splits", splits_py=SPLITS)
        return {"main": main, "tip": r.commit("Document splits", readme=README + "\nShows splits.\n")}

    def check(r, f):
        yield r.parents("main") == 2, "the last commit on main is a merge commit"
        yield r.rev("main^1") == f["main"] and r.rev("main^2") == f["tip"], "it joins main and splits"
        yield not r.rev("refs/heads/splits"), "the branch splits is deleted"


@drill("merge-conflict", "Both sides are right", "Branches", "merge, conflict markers",
       "main and the branch marathon both changed the demo line in pace.py. You want both demos.",
       ["Merge marathon into main", "Keep both print lines, main's first", "Leave no conflict markers"],
       ["Start the merge, then open pace.py and look for <<<<<<<.",
        "Edit the block until it reads the way you want, then git add and git commit."],
       ["git merge marathon",
        "# in pace.py keep both print lines and delete the <<<<<<<, ======= and >>>>>>> lines",
        "git add pace.py", "git commit --no-edit"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "marathon")
        tip = r.commit("Demo a marathon", pace_py=PACE.replace(DEMO, "    print(pace(42.2, 210))\n"))
        r.git("switch", "-q", "main")
        main = r.commit("Demo a half marathon", pace_py=PACE.replace(DEMO, "    print(pace(21.1, 105))\n"))
        return {"main": main, "tip": tip}

    def check(r, f):
        text = r.show("main", "pace.py")
        yield r.ok("merge-base", "--is-ancestor", f["tip"], "main") and r.ok("merge-base", "--is-ancestor", f["main"], "main"), "main contains both histories"
        yield "<<<<" not in text and ">>>>" not in text and "====" not in text, "no conflict markers are left"
        yield 0 < text.find("print(pace(21.1, 105))") < text.find("print(pace(42.2, 210))"), "both demo lines are there, main's first"
        yield r.clean(), "the merge is finished"


@drill("rebase", "Catch up without a merge commit", "Branches", "rebase",
       "While you worked on splits, main moved on. You want your two commits to sit on top of the new main.",
       ["Move splits onto the tip of main", "Create no merge commit", "Don't change main"],
       ["Replaying commits on a new base has its own command.", "Be on splits, then git rebase main."],
       ["git switch splits", "git rebase main"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "splits")
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Explain splits", **{"docs.md": "splits(km, minutes)\n"})
        r.git("switch", "-q", "main")
        main = r.commit("Improve README", readme=README + "\nRun it with Python 3.\n")
        r.git("switch", "-q", "splits")
        return {"main": main}

    def check(r, f):
        yield r.rev("main") == f["main"], "main hasn't changed"
        yield r.ok("merge-base", "--is-ancestor", "main", "splits"), "splits starts from the tip of main"
        yield r.subjects("main..splits") == ["Explain splits", "Add splits"], "both commits are there, in order"
        yield r.linear("splits"), "there's no merge commit"


@drill("rebase-conflict", "A rebase that stops halfway", "Branches", "rebase --continue",
       "Same situation, but this time the branch half and main changed the same line. The rebase will stop "
       "and wait for you. Your branch's version (21.1 km) is the right one.",
       ["Rebase half onto main", "Keep print(pace(21.1, 105))", "Finish with no merge commit"],
       ["When it stops, fix the file and stage it. Don't commit by hand.",
        "git add pace.py, then git rebase --continue. If you get lost, git rebase --abort puts everything back."],
       ["git rebase main", "# in pace.py keep only the print(pace(21.1, 105)) line and delete the markers",
        "git add pace.py", "git rebase --continue"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "half")
        r.commit("Demo a half marathon", pace_py=PACE.replace(DEMO, "    print(pace(21.1, 105))\n"))
        r.git("switch", "-q", "main")
        main = r.commit("Demo five kilometres", pace_py=PACE.replace(DEMO, "    print(pace(5, 25))\n"))
        r.git("switch", "-q", "half")
        return {"main": main}

    def check(r, f):
        text = r.show("half", "pace.py")
        yield r.rev("main") == f["main"] and r.ok("merge-base", "--is-ancestor", "main", "half"), "half sits on top of main"
        yield text == PACE.replace(DEMO, "    print(pace(21.1, 105))\n"), "pace.py has your line and no markers"
        yield r.count("main..half") == 1 and r.linear("half"), "there's one commit and no merge commit"
        yield r.branch() == "half" and r.clean(), "the rebase is finished"


@drill("squash", "Tidy up before the pull request", "Branches", "rebase -i, reset --soft",
       "The branch splits has four messy commits: wip, fix, wip again, typo. Reviewers should see one.",
       ["Turn the four commits into one", "Keep the final content the same", "Write a real message"],
       ["Interactive rebase lets you combine commits: git rebase -i main.",
        "Keep pick on the first line and change the others to squash (or fixup)."],
       ["git rebase -i main     # pick the first, squash the other three",
        "# alternative: git reset --soft main, then one git commit"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "splits")
        r.commit("wip", splits_py="def splits():\n    pass\n")
        r.commit("fix", splits_py=SPLITS.replace("kilometre", "km"))
        r.commit("wip again", readme=README + "\nShows spilts.\n")
        r.commit("typo", splits_py=SPLITS, readme=README + "\nShows splits.\n")
        return {"tree": r.git("rev-parse", "HEAD^{tree}"), "main": r.rev("main")}

    def check(r, f):
        subject = (r.subjects("-1") or [""])[0].lower()
        yield r.rev("main") == f["main"] and r.count("main..splits") == 1, "splits has exactly one commit on top of main"
        yield r.ask("rev-parse", "splits^{tree}") == f["tree"], "the content is unchanged"
        yield len(subject) > 8 and not subject.startswith(("wip", "fix", "typo")), "the message describes the change"


@drill("split-commit", "One commit too big", "Branches", "reset (mixed)",
       "Your last commit, 'Stuff', contains new code and a README change. It isn't pushed. "
       "The review will be easier if they are separate.",
       ["Replace it with two commits: one only for splits.py, one only for README.md"],
       ["Undo the commit but keep the files as they are.",
        "git reset HEAD~1 does that: the changes return to your working folder, unstaged."],
       ["git reset HEAD~1", "git add splits.py", 'git commit -m "Add splits"', "git add README.md",
        'git commit -m "Document splits"'])
class _:
    def setup(r):
        base = r.rev("HEAD")
        r.commit("Stuff", splits_py=SPLITS, readme=README + "\nShows splits.\n")
        return {"base": base, "tree": r.git("rev-parse", "HEAD^{tree}")}

    def check(r, f):
        yield r.count(f["base"] + "..HEAD") == 2, "there are two commits instead of one"
        yield r.ask("rev-parse", "HEAD^{tree}") == f["tree"], "the final content is the same"
        touched = sorted(r.ask("show", "--name-only", "--format=", rev) for rev in ("HEAD", "HEAD~1"))
        yield touched == ["README.md", "splits.py"], "each commit touches one file"


@drill("rebase-onto", "Branched from the wrong branch", "Branches", "rebase --onto",
       "You started splits from experiment instead of main. The experiment is going nowhere, but splits is "
       "ready. Right now a pull request would include the experiment's commits.",
       ["Move only the commits of splits onto main", "Leave main and experiment as they are"],
       ["A plain git rebase main would bring the experiment along.",
        "git rebase --onto <new base> <old base> <branch>"],
       ["git rebase --onto main experiment splits"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "experiment")
        r.commit("Try a new format", **{"format.py": "x = 1\n"})
        exp = r.commit("Try harder", **{"format.py": "x = 2\n"})
        r.git("switch", "-q", "-c", "splits")
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Document splits", readme=README + "\nShows splits.\n")
        return {"exp": exp, "main": r.rev("main")}

    def check(r, f):
        yield r.subjects("main..splits") == ["Document splits", "Add splits"], "splits has only its own two commits"
        yield r.rev("splits~2") == f["main"], "it starts from main"
        yield r.rev("main") == f["main"] and r.rev("experiment") == f["exp"], "main and experiment haven't changed"


@drill("cherry-pick", "Take just the fix", "Branches", "cherry-pick, log <branch>",
       "The branch experiment isn't ready, but one of its commits fixes a crash when the distance is zero. "
       "main needs that fix today.",
       ["Bring only the crash fix onto main", "Bring nothing else from experiment"],
       ["Find the commit with git log --oneline experiment.", "git cherry-pick <hash>, run from main."],
       ["git switch main", "git log --oneline experiment", "git cherry-pick experiment~1"])
class _:
    def setup(r):
        main = r.rev("main")
        r.git("switch", "-q", "-c", "experiment")
        r.commit("Try a new format", **{"format.py": "x = 1\n"})
        r.commit("Fix crash on zero distance", pace_py=PACE.replace(
            "    seconds = round", '    if km <= 0:\n        raise ValueError("km must be positive")\n    seconds = round'))
        r.commit("Try harder", **{"format.py": "x = 2\n"})
        r.git("switch", "-q", "main")
        return {"main": main}

    def check(r, f):
        yield "km must be positive" in r.show("main", "pace.py"), "the fix is on main"
        yield not r.tracked("format.py", "main"), "the experiment's file isn't"
        yield r.count(f["main"] + "..main") == 1, "main gained exactly one commit"


# ---------------------------------------------------------------- Rescue

@drill("revert", "Undo something already pushed", "Rescue", "revert",
       "The commit 'Round down' made every pace slightly wrong. It's pushed, others have it, and there is "
       "good work after it.",
       ["Undo only 'Round down' with a new commit", "Don't rewrite any pushed history", "Push the result"],
       ["Rewriting shared history would break everyone else. Add a commit that does the opposite.",
        "Find the hash with git log --oneline, then git revert <hash>."],
       ["git log --oneline", "git revert --no-edit HEAD~1", "git push"])
class _:
    def setup(r):
        r.commit("Round down", pace_py=PACE.replace("round(minutes", "int(minutes"))
        tip = r.commit("Improve README", readme=README + "\nRun it with Python 3.\n")
        r.git("push", "-q")
        return {"tip": tip}

    def check(r, f):
        yield "round(minutes" in r.show("main", "pace.py"), "the rounding is correct again"
        yield "Python 3" in r.show("main", "README.md"), "the later README work is kept"
        yield r.ok("merge-base", "--is-ancestor", f["tip"], "main"), "the old history is intact"
        yield r.ask("ls-remote", "origin", "refs/heads/main")[:40] == r.rev("main") != f["tip"], "it's pushed"


@drill("revert-merge", "Back out a whole merge", "Rescue", "revert -m",
       "Merging splits broke things, and the merge is already pushed. You need main to behave as before, today.",
       ["Undo the merge with a new commit", "Keep the history"],
       ["A merge has two parents, so Git asks which side is the mainline.",
        "git revert -m 1 <merge>: 1 is the branch you were on when merging, here main."],
       ["git revert -m 1 --no-edit HEAD"])
class _:
    def setup(r):
        tree = r.git("rev-parse", "HEAD^{tree}")
        r.git("switch", "-q", "-c", "splits")
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Document splits", readme=README + "\nShows splits.\n")
        r.git("switch", "-q", "main")
        r.git("merge", "-q", "--no-ff", "splits", "-m", "Merge splits")
        r.git("push", "-q")
        return {"tree": tree, "tip": r.rev("HEAD")}

    def check(r, f):
        yield r.ask("rev-parse", "main^{tree}") == f["tree"], "main's content is as it was before the merge"
        yield r.ok("merge-base", "--is-ancestor", f["tip"], "main") and r.rev("main") != f["tip"], "the merge is still in the history"


@drill("reflog", "Reset too far", "Rescue", "reflog, reset --hard",
       "You meant to drop one commit and typed git reset --hard HEAD~3. Three commits have vanished from "
       "git log. Nothing was pushed.",
       ["Get all three commits back on main"],
       ["Git remembers every place HEAD has been.",
        "git reflog lists them. HEAD@{1} is where you were before the last move."],
       ["git reflog", "git reset --hard HEAD@{1}"])
class _:
    def setup(r):
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Document splits", readme=README + "\nShows splits.\n")
        tip = r.commit("Explain splits", **{"docs.md": "splits(km, minutes)\n"})
        r.git("reset", "-q", "--hard", "HEAD~3")
        return {"tip": tip}

    def check(r, f):
        yield r.rev("main") == f["tip"], "main has the three commits again"
        yield r.clean(), "nothing is left uncommitted"


@drill("deleted-branch", "Deleted the wrong branch", "Rescue", "reflog, branch <name> <commit>",
       "You ran git branch -D splits. It was never merged and never pushed.",
       ["Bring back the branch splits with its commit"],
       ["Deleting a branch deletes a name, not the commits.",
        "Find the commit 'Add splits' in git reflog, then git branch splits <hash>."],
       ["git reflog", "git branch splits HEAD@{1}"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "splits")
        tip = r.commit("Add splits", splits_py=SPLITS)
        r.git("switch", "-q", "main")
        r.git("branch", "-D", "splits")
        return {"tip": tip}

    def check(r, f):
        yield r.rev("refs/heads/splits") == f["tip"], "splits is back, with its commit"


@drill("stash", "Interrupted halfway", "Rescue", "stash -u, stash pop",
       "You're halfway through work on the branch splits: one changed file and one new file, nothing ready to "
       "commit. Someone needs a line added to the README on main, now.",
       ["Set your unfinished work aside", "On main, commit the line 'Needs Python 3.' at the end of README.md",
        "Return to splits with the unfinished work back, uncommitted"],
       ["git stash puts changes away, but by default it leaves new files behind.",
        "git stash -u includes untracked files. git stash pop brings everything back."],
       ["git stash -u", "git switch main", 'echo "Needs Python 3." >> README.md',
        'git commit -am "State the Python version"', "git switch splits", "git stash pop"])
class _:
    def setup(r):
        main = r.rev("main")
        r.git("switch", "-q", "-c", "splits")
        r.sub("pace.py", DEMO, "    print('half done')\n")
        r.write("splits.py", SPLITS)
        return {"main": main}

    def check(r, f):
        yield r.count(f["main"] + "..main") == 1 and "Needs Python 3." in r.show("main", "README.md"), "main has the README commit"
        yield not r.tracked("splits.py", "main") and "half done" not in r.show("main", "pace.py"), "no unfinished work slipped onto main"
        yield r.branch() == "splits", "you're back on splits"
        yield "half done" in r.read("pace.py") and r.read("splits.py") == SPLITS and r.rev("splits") == f["main"], "the unfinished work is back, uncommitted"
        yield not r.ask("stash", "list"), "the stash is empty"


@drill("purge-secret", "A key in the history", "Rescue", "rebase -i (edit), rm --cached",
       "Three commits ago, 'Add settings' included .env with an API key. Nothing is pushed yet, so you can "
       "still rewrite it. (Once a key has been pushed, revoke it first: cleaning the history isn't enough.)",
       ["No commit on main may contain .env", "Keep all three commits, including settings.toml"],
       ["Deleting the file in a new commit leaves it in the old ones. You have to change the old commit.",
        "git rebase -i HEAD~3, change pick to edit on 'Add settings', fix it, amend, continue."],
       ["git rebase -i HEAD~3     # change pick to edit on the first line", "git rm --cached .env",
        "git commit --amend --no-edit", "git rebase --continue"])
class _:
    def setup(r):
        r.commit("Add settings", **{".env": "API_KEY=not-a-real-key\n", "settings.toml": "units = 'km'\n"})
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Document splits", readme=README + "\nShows splits.\n")
        return {}

    def check(r, f):
        yield bool(r.rev("main")) and not r.ask("log", "--branches", "--tags", "--format=%h", "--", ".env"), "no commit contains .env"
        yield r.subjects("origin/main..main") == ["Document splits", "Add splits", "Add settings"], "all three commits are still there"
        yield r.tracked("settings.toml", "main"), "settings.toml is kept"
        yield r.branch() == "main", "the rebase is finished"


# ---------------------------------------------------------------- Investigate

@drill("bisect", "Find the commit that broke it", "Investigate", "bisect run",
       "The tests fail on main. They passed at the tag v1.0, about forty commits ago, and the commit "
       "messages don't help.",
       ["Find the first commit where the tests fail", "Put a tag named culprit on it",
        "Leave bisect mode when you're done"],
       ["Git can do a binary search. Tell it one bad commit and one good one.",
        "git bisect start HEAD v1.0, then git bisect run " + PY + " -m unittest"],
       ["git bisect start HEAD v1.0", f"git bisect run {PY} -m unittest", "git tag culprit refs/bisect/bad",
        "git bisect reset"])
class _:
    def setup(r):
        r.git("tag", "v1.0")
        where, bad = random.randint(12, 30), None
        for i in range(40):
            if i == where:
                bad = r.commit("Update", pace_py=PACE.replace("round(minutes", "int(minutes"))
            else:
                r.commit("Update", **{"log.md": f"entry {i}\n"})
        return {"bad": bad}

    def check(r, f):
        yield bool(r.rev("refs/tags/culprit")), "there's a tag named culprit"
        yield r.rev("refs/tags/culprit") == f["bad"], "it's on the commit that broke the tests"
        yield r.branch() == "main", "you've left bisect mode"


@drill("pickaxe", "Where did that line go?", "Investigate", "log -S",
       "You're sure pace.py once had a constant called MARATHON_KM. It's gone, and no message mentions it.",
       ["Find the commit that removed MARATHON_KM", "Put a tag named removed on it"],
       ["git log can search for commits that changed how often a text appears.",
        'git log -S"MARATHON_KM" --oneline lists two commits: one added it, one removed it.'],
       ['git log --oneline -S"MARATHON_KM"', 'git tag removed $(git log -1 --format=%h -S"MARATHON_KM")'])
class _:
    def setup(r):
        gone = None
        for i in range(24):
            files = {"log.md": f"entry {i}\n"}
            if i == 5:
                files["pace_py"] = "MARATHON_KM = 42.195\n\n\n" + PACE
            if i == 16:
                files["pace_py"] = PACE
            sha = r.commit("Update", **files)
            gone = sha if i == 16 else gone
        return {"gone": gone}

    def check(r, f):
        yield bool(r.rev("refs/tags/removed")), "there's a tag named removed"
        yield r.rev("refs/tags/removed") == f["gone"], "it's on the right commit"


@drill("blame", "Who last touched this line?", "Investigate", "blame, show",
       "In pace.py, the line that starts with 'total = round' looks odd. Before changing it you want to read "
       "the commit that last changed it.",
       ["Find the commit that last changed that line", "Put a tag named last-touch on it"],
       ["There's a command that prints the commit beside every line of a file.",
        "git blame pace.py. Then git show <hash> to read the reason."],
       ["git blame pace.py", "git tag last-touch <the hash beside that line>"])
class _:
    def setup(r):
        text = PACE.replace("round(km * seconds_per_km)", "round(km * seconds_per_km + 0.4)")
        sha = r.commit("Match race clocks, which round up", pace_py=text)
        r.commit("Reword docstring", pace_py=text.replace("Return the finish", "Give the finish"))
        r.commit("Change demo", pace_py=text.replace("Return the finish", "Give the finish").replace(DEMO, "    print(pace(5, 25))\n"))
        return {"sha": sha}

    def check(r, f):
        yield bool(r.rev("refs/tags/last-touch")), "there's a tag named last-touch"
        yield r.rev("refs/tags/last-touch") == f["sha"], "it's on the right commit"


# ---------------------------------------------------------------- Remotes

@drill("diverged", "Push rejected", "Remotes", "fetch, pull --rebase, push",
       "You committed on main. So did a colleague, who pushed first. Your git push will be rejected.",
       ["Publish your commit", "Keep your colleague's commit", "Keep the history in a straight line"],
       ["You need their commit before you can push yours. Never force here.",
        "git pull --rebase puts your commit on top of theirs."],
       ["git pull --rebase", "git push"])
class _:
    def setup(r):
        mine = "Add splits"
        r.git("switch", "-q", "-c", "other")
        theirs = r.commit("Improve README", readme=README + "\nRun it with Python 3.\n")
        r.git("push", "-q", "origin", "other:main")
        r.git("update-ref", "refs/remotes/origin/main", "main")
        r.git("switch", "-q", "main")
        r.git("branch", "-D", "other")
        r.commit(mine, splits_py=SPLITS)
        return {"theirs": theirs}

    def check(r, f):
        yield r.ok("merge-base", "--is-ancestor", f["theirs"], "main"), "your colleague's commit is kept"
        yield r.tracked("splits.py", "main"), "your commit is there"
        yield r.linear("main"), "the history is a straight line"
        yield r.ask("ls-remote", "origin", "refs/heads/main")[:40] == r.rev("main"), "it's pushed"


@drill("force-with-lease", "Rewrite a branch you pushed", "Remotes", "push --force-with-lease",
       "Your branch splits is pushed and only you use it. Its last commit message says 'Add splts'. "
       "After you fix it, a normal push will be refused.",
       ["Correct the message to 'Add splits'", "Update the branch on origin", "Don't touch main"],
       ["Amending makes a new commit, so your branch and origin's now disagree.",
        "Use --force-with-lease, not --force: it stops if someone else pushed in the meantime."],
       ['git commit --amend -m "Add splits"', "git push --force-with-lease"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "splits")
        r.commit("Add splts", splits_py=SPLITS)
        r.git("push", "-q", "-u", "origin", "splits")
        return {"main": r.rev("main")}

    def check(r, f):
        yield r.subjects("main..splits") == ["Add splits"], "there's one commit, with the right message"
        yield r.ask("ls-remote", "origin", "refs/heads/splits")[:40] == r.rev("splits"), "origin has the new version"
        yield r.ask("ls-remote", "origin", "refs/heads/main")[:40] == f["main"] == r.rev("main"), "main hasn't changed"


@drill("upstream", "Your fork is behind", "Remotes", "remote add, merge --ff-only",
       "origin is your fork. The original project, at ../upstream.git, has two new commits. "
       "This repository doesn't know about it yet.",
       ["Add the original as a remote named upstream", "Bring main up to date with it", "Update your fork too"],
       ["git remote add <name> <address>, then fetch it.",
        "git merge --ff-only upstream/main moves main forward, and refuses if it can't do so cleanly."],
       ["git remote add upstream ../upstream.git", "git fetch upstream", "git switch main",
        "git merge --ff-only upstream/main", "git push"])
class _:
    def setup(r):
        r.git("clone", "-q", "--bare", "../origin.git", "../upstream.git")
        r.git("switch", "-q", "-c", "other")
        r.commit("Improve README", readme=README + "\nRun it with Python 3.\n")
        tip = r.commit("Add splits", splits_py=SPLITS)
        r.git("push", "-q", "../upstream.git", "other:main")
        r.git("switch", "-q", "main")
        r.git("branch", "-D", "other")
        return {"tip": tip}

    def check(r, f):
        yield "upstream" in r.ask("remote").split(), "there's a remote named upstream"
        yield r.rev("refs/remotes/upstream/main") == f["tip"], "you've fetched it"
        yield r.rev("main") == f["tip"], "main is up to date"
        yield r.ask("ls-remote", "origin", "refs/heads/main")[:40] == f["tip"], "your fork is up to date"


@drill("prune", "Branches that no longer exist", "Remotes", "fetch --prune, branch --merged",
       "git branch -a shows a long list. On the server, old-docs and old-tests were merged and deleted. "
       "The local branch idea isn't merged and you still want it.",
       ["Remove the stale origin/ entries", "Delete the two merged local branches", "Keep idea"],
       ["fetch doesn't forget deleted branches unless you ask it to.",
        "git fetch --prune, git branch --merged, then git branch -d for each one."],
       ["git fetch --prune", "git branch --merged", "git branch -d old-docs old-tests"])
class _:
    def setup(r):
        for name in ("old-docs", "old-tests"):
            r.git("switch", "-q", "-c", name, "main")
            r.commit("Work on " + name, **{name + ".md": "done\n"})
            r.git("push", "-q", "-u", "origin", name)
            r.git("switch", "-q", "main")
            r.git("merge", "-q", "--no-ff", name, "-m", "Merge " + name)
        r.git("push", "-q")
        r.git("switch", "-q", "-c", "idea")
        idea = r.commit("Sketch an idea", **{"idea.md": "maybe\n"})
        r.git("switch", "-q", "main")
        for name in ("old-docs", "old-tests"):
            r.git("--git-dir=../origin.git", "branch", "-D", name)
        return {"idea": idea}

    def check(r, f):
        remote = r.ask("branch", "-r", "--format=%(refname:short)").split()
        local = r.ask("branch", "--format=%(refname:short)").split()
        yield not {"origin/old-docs", "origin/old-tests"} & set(remote), "the stale origin/ entries are gone"
        yield bool(local) and not {"old-docs", "old-tests"} & set(local), "the merged local branches are gone"
        yield r.rev("refs/heads/idea") == f["idea"], "idea is still there"


@drill("release-tag", "Tag the right commit", "Remotes", "tag -a, push <tag>",
       "Version 1.0.0 is the commit 'Finish 1.0', but two more commits have landed since. "
       "Tags aren't pushed automatically.",
       ["Put an annotated tag v1.0.0 on 'Finish 1.0'", "Push the tag to origin"],
       ["git tag accepts a commit at the end. -a makes it annotated, with author, date and message.",
        'git tag -a v1.0.0 -m "..." <hash>, then git push origin v1.0.0'],
       ["git log --oneline", 'git tag -a v1.0.0 -m "First stable version" HEAD~2', "git push origin v1.0.0"])
class _:
    def setup(r):
        sha = r.commit("Finish 1.0", readme=README + "\nVersion 1.0.0\n")
        r.commit("Add splits", splits_py=SPLITS)
        r.commit("Document splits", **{"docs.md": "splits(km, minutes)\n"})
        r.git("push", "-q")
        return {"sha": sha}

    def check(r, f):
        yield r.rev("refs/tags/v1.0.0") == f["sha"], "v1.0.0 is on 'Finish 1.0'"
        yield r.ask("cat-file", "-t", "refs/tags/v1.0.0") == "tag", "it's an annotated tag"
        yield bool(r.ask("ls-remote", "--tags", "origin", "v1.0.0")), "it's pushed"


# ---------------------------------------------------------------- Power tools

@drill("worktree", "Two branches open at once", "Power tools", "worktree add, worktree remove",
       "You're deep in unfinished work on splits and need a hotfix on another branch. This time, don't stash: "
       "open a second working folder instead.",
       ["Create the branch hotfix from main in a second folder, ../hotfix",
        "There, commit the line 'Needs Python 3.' at the end of README.md",
        "Remove the second folder and keep the branch", "Leave your unfinished work alone"],
       ["One repository can have several working folders. See git worktree.",
        "git worktree add -b hotfix ../hotfix main, and later git worktree remove ../hotfix"],
       ["git worktree add -b hotfix ../hotfix main", 'echo "Needs Python 3." >> ../hotfix/README.md',
        'git -C ../hotfix commit -am "State the Python version"', "git worktree remove ../hotfix"])
class _:
    def setup(r):
        r.git("switch", "-q", "-c", "splits")
        r.sub("pace.py", DEMO, "    print('half done')\n")
        r.write("splits.py", SPLITS)
        return {"main": r.rev("main")}

    def check(r, f):
        yield r.rev("hotfix~1") == f["main"] and "Needs Python 3." in r.show("hotfix", "README.md"), "hotfix has one commit on top of main"
        yield not (r.path.parent / "hotfix").exists() and len(r.ask("worktree", "list").splitlines()) == 1, "the second folder is removed"
        yield r.branch() == "splits" and "half done" in r.read("pace.py") and r.read("splits.py") == SPLITS, "your unfinished work is untouched"


@drill("hook", "Refuse a bad commit", "Power tools", "hooks (pre-commit)",
       "You keep committing code with failing tests. Make Git run the tests before every commit and refuse if "
       "they fail.",
       ["Create a pre-commit hook that runs the tests", "A commit must be refused when they fail"],
       ["Hooks are scripts in .git/hooks, and the file name decides when they run.",
        "The file is .git/hooks/pre-commit, starting with #!/bin/sh. On Linux it must be executable."],
       [f"printf '#!/bin/sh\\n{PY} -m unittest\\n' > .git/hooks/pre-commit", "chmod +x .git/hooks/pre-commit"])
class _:
    def setup(r):
        return {}

    def check(r, f):
        yield (r.path / ".git/hooks/pre-commit").exists(), "there's a pre-commit hook"
        tip, saved = r.rev("HEAD"), r.read("pace.py")
        good = r.ok("commit", "--allow-empty", "-m", "check: should pass")
        if good:
            r.run("reset", "-q", "--soft", tip)
        r.write("pace.py", "def pace(km, minutes):\n    return 'broken on purpose'\n\n\ndef finish(*a):\n    return ''\n")
        bad = r.ok("commit", "--allow-empty", "-m", "check: should fail")
        if bad:
            r.run("reset", "-q", "--soft", tip)
        r.write("pace.py", saved)
        yield good, "a commit goes through when the tests pass"
        yield not bad, "a commit is refused when the tests fail"


@drill("submodule", "A repository inside a repository", "Power tools", "submodule add",
       "You want to use a small library, ../lib.git, at one exact version without copying its files.",
       ["Add ../lib.git as a submodule at vendor/lib", "Commit it"],
       ["git submodule add <address> <folder>",
        "Git blocks submodules from local folders by default. Allow it for this one command with "
        "git -c protocol.file.allow=always submodule add ..."],
       ["git -c protocol.file.allow=always submodule add ../lib.git vendor/lib", 'git commit -m "Add lib as a submodule"'])
class _:
    def setup(r):
        r.git("clone", "-q", "--bare", "../origin.git", "../lib.git")
        return {}

    def check(r, f):
        yield r.tracked(".gitmodules"), ".gitmodules is committed"
        yield r.ask("ls-tree", "HEAD", "vendor/lib").startswith("160000"), "vendor/lib is recorded as a submodule"
        yield (r.path / "vendor/lib/pace.py").exists(), "its files are there"
        yield r.clean(), "nothing is left uncommitted"


# ---------------------------------------------------------------- Command line

def load():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"passed": [], "current": None, "hints": {}, "exam": []}


def save(state):
    BASE.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def remove(folder):
    def unlock(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if folder.exists():
        key = "onexc" if sys.version_info >= (3, 12) else "onerror"
        try:
            shutil.rmtree(folder, **{key: unlock})
        except OSError:
            sys.exit(f"Can't rebuild {folder}.\nClose any editor or terminal that is open in it, then try again.")


def folder_of(n):
    return BASE / f"{n:02d}-{DRILLS[n - 1]['slug']}"


def start(n, state):
    d, folder = DRILLS[n - 1], folder_of(n)
    remove(folder)
    r = fresh(folder)
    facts = d["cls"].setup(r)
    (folder / "facts.json").write_text(json.dumps(facts), encoding="utf-8")
    state["current"] = n
    state["hints"].pop(str(n), None)
    save(state)
    print(f"\n{n}. {d['title']}\n\n{d['story']}\n\nYour goal:")
    for goal in d["goals"]:
        print("  -", goal)
    print(f'\nGo there:    cd "{r.path.as_posix()}"\nLook first:  git status   and   git log --oneline --graph --all')
    print(f'Then check:  {PY} "{Path(__file__).resolve().as_posix()}" check\n')


def check(n, state):
    folder = folder_of(n)
    if not (folder / "facts.json").exists():
        sys.exit(f"Scenario {n} isn't built yet. Run: start {n}")
    facts = json.loads((folder / "facts.json").read_text(encoding="utf-8"))
    passed = True
    print(f"\n{n}. {DRILLS[n - 1]['title']}")
    for good, text in DRILLS[n - 1]["cls"].check(Repo(folder / "work"), facts):
        print("  ok      " if good else "  not yet ", text)
        passed = passed and good
    if passed and n not in state["passed"]:
        state["passed"].append(n)
    if passed and n in state["exam"]:
        state["exam"].remove(n)
        print(f"\nExam: {len(state['exam'])} to go." if state["exam"] else "\nExam finished.")
    save(state)
    print(f"\nPassed. {len(state['passed'])} of {len(DRILLS)} done.\n" if passed
          else f"\nNot there yet. Keep going, ask for a hint, or start {n} again for a fresh copy.\n")
    return passed


def main(args):
    sys.stdout.reconfigure(errors="replace")
    state = load()
    command = args[0] if args else "help"
    if command == "list":
        level = None
        for n, d in enumerate(DRILLS, 1):
            if d["level"] != level:
                level = d["level"]
                print(f"\n{level}")
            print(f"  [{'x' if n in state['passed'] else ' '}] {n:2d}  {d['title']:36s} {d['features']}")
        return print(f"\n{len(state['passed'])} of {len(DRILLS)} passed\n")
    if command == "exam":
        state["exam"] = sorted(random.sample(range(1, len(DRILLS) + 1), 5))
        save(state)
        return print("\nYour exam:", ", ".join(map(str, state["exam"])),
                     "\nStart each one and check it. Hints and solutions are off for these until you pass them."
                     "\nTo give up on the exam: exam-stop\n")
    if command == "exam-stop":
        state["exam"] = []
        return save(state)
    if command == "next":
        todo = [n for n in range(1, len(DRILLS) + 1) if n not in state["passed"]]
        return start(todo[0], state) if todo else print("All scenarios passed. Try: exam")
    if command not in ("start", "check", "hint", "solution"):
        return print(__doc__)
    try:
        n = int(args[1]) if len(args) > 1 else state["current"]
    except ValueError:
        n = 0
    if n is None or not 1 <= n <= len(DRILLS):
        sys.exit(f"Which scenario? Give a number from 1 to {len(DRILLS)}.")
    if command == "start":
        start(n, state)
    elif command == "check":
        check(n, state)
    elif n in state["exam"]:
        print("This one is part of your exam: no hints or solutions until you pass it.")
    elif command == "hint":
        seen = min(state["hints"].get(str(n), 0) + 1, len(DRILLS[n - 1]["hints"]))
        state["hints"][str(n)] = seen
        save(state)
        for i, text in enumerate(DRILLS[n - 1]["hints"][:seen], 1):
            print(f"Hint {i}: {text}")
    else:
        print("\n".join(DRILLS[n - 1]["solution"]))


if __name__ == "__main__":
    main(sys.argv[1:])
