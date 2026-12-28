# AGENTS.md

Rules for anyone, person or agent, changing this repository. It holds rules for this site only.

## Read first

- [README.md](README.md): what the site is, how to run it, and where each kind of file goes.
- [REFRESH.md](REFRESH.md): before refreshing data, fetching a source or touching a dataset.
- [DESIGN.md](DESIGN.md): before changing a page or writing copy.
- `issues.md` and `backlog.md`: known bugs and planned work.

## This repository is public

- Never put a person's private details in a file, commit message, branch name or pull request: names of private people, device names, local folder paths, private accounts, links to private sessions, or notes about unrelated projects.
- `tools/check_public.py` checks files, commit names, emails and messages for the patterns a script can find. Turn it on for every push with `git config core.hooksPath tools/hooks`. Read the diff for the rest.
- Never commit a key, a token or a cookie.

## One main checkout

On a local machine, work in the one main checkout and start branches with `git switch`. If it has uncommitted work, leave that alone and use a worktree inside it at `.claude/worktrees/<name>`. Never put a clone or worktree beside it.

## Facts and sources

- The site is neutral. Report what happened and what was said; never rate a claim or say who is right.
- Every claim cites a page that was fetched and contains it. A search snippet is not a source.
- Quotes are word for word. `make quotes` checks them against the source page.
- Do not guess a value. Leave it out, or say it is not known.
- Commit the raw response beside the data taken from it, without keys or private details.
- Change the generator, not its output: `site/data/*.js` and `site/llms.txt` come from `tools/build.py`.

## Code

- Make the smallest change that works. Vanilla JavaScript, static HTML and the Python standard library. Ask before adding a dependency; pin it with `==` and check it for known advisories.
- Type hints on functions and `pathlib` for paths. Resolve a default path inside the function, so a test can redirect it.
- Keep each list or constant in one place and derive the rest.
- Raise on errors. A check that examined nothing must fail, and should print how many items it read.

## Tests

- `make check` runs every offline gate and must pass before a commit.
- A new check needs one case that passes and one that must fail.
- For a page change, look at it at 375×812 and 1280×800 and run `make final`.

## Git

- Commit under the owner's GitHub username. Never make an agent the author or a co-author; a plain sentence in the message may credit one.
- Work on a branch. Keep few pull requests open and build on an open one.
- Merge only with the owner's approval, by pushing the checked branch to `main` (`git push origin <branch>:main`). GitHub's merge button can add names and co-authors. Never rewrite someone else's branch.
