# Publishing this repository to GitHub

This repository was created locally with a placeholder commit author
(`Your Name <you@example.com>`) because no GitHub account was connected when it was built.
Follow these steps once to make the history yours and push it.

> **Why the email matters:** GitHub only counts commits on your contribution graph when the
> commit email matches a verified email on your account, or your private
> `ID+username@users.noreply.github.com` address (GitHub → Settings → Emails). Commits made as
> `you@example.com` won't count.

## 1. Set your identity for this repository

```bash
cd keepwarm
git config user.name  "Your Real Name"
git config user.email "ID+username@users.noreply.github.com"   # or a verified email
```

## 2. Rewrite the author on every commit

```bash
git rebase --root --exec "git commit --amend --reset-author --no-edit"
git tag -fa v0.1.0 -m "Keepwarm 0.1.0"     # move the release tag to the rewritten last commit
git log --format="%h %an <%ae> %s" | head   # check
```

`--reset-author` keeps each commit's message and content but sets you as the author and the
commit time to now. To keep the original times instead, use `git filter-repo --mailmap` (needs
[git-filter-repo](https://github.com/newren/git-filter-repo)).

## 3. Replace the placeholders

`YOUR-USERNAME` appears in the README badge, the changelog links, the security policy and the
issue-template config. Replace it with your GitHub username and commit:

```bash
grep -rl "YOUR-USERNAME" --exclude-dir=node_modules --exclude-dir=.git --exclude=PUSHING.md . \
  | xargs sed -i 's/YOUR-USERNAME/your-username/g'      # macOS: sed -i ''
git commit -am "docs: point links at the GitHub repository"
git tag -fa v0.1.0 -m "Keepwarm 0.1.0"
```

## 4. Create the GitHub repository and push

Create an **empty** repository named `keepwarm` (no README, licence or .gitignore). Then:

```bash
git remote add origin https://github.com/your-username/keepwarm.git
git push -u origin main
git push origin v0.1.0
```

Or with the GitHub CLI:

```bash
gh repo create keepwarm --public --source . --push \
  --description "A lightweight CRM for small teams that keeps every deal warm"
git push origin v0.1.0
```

## 5. Finishing touches

- Check the **Actions** tab: the CI workflow (API, web, end-to-end and Docker jobs) runs on the
  first push.
- Add topics such as `crm`, `sales-pipeline`, `small-business`, `fastapi`, `react`, `postgresql`.
- Create a release from the `v0.1.0` tag and paste the 0.1.0 section of `CHANGELOG.md`.
- Turn on private vulnerability reporting (Settings → Security) so `SECURITY.md` works.

## Working on Windows

The repository uses LF line endings (`.gitattributes`: `* text=auto eol=lf`) and was packaged
with `core.fileMode false`. If `git status` shows every file as modified after unzipping, run
`git config core.autocrlf false` and `git checkout -- .`.
