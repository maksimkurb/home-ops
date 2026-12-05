# SOPS History Scrub

Every `*.sops.*` file in the git history that was encrypted before the move to the post-quantum age key
is encrypted to a classic X25519 recipient. A ciphertext that is stored today can be decrypted later, so
these old versions have to go. The current files on `main` are already post-quantum and are not touched.

`scripts/scrub-sops-history.py` rewrites every branch with `git filter-repo`:

- A SOPS blob whose recipients are all `age1pq1...` is kept as it is.
- Any other SOPS blob (recognized by `ENC[AES256_GCM` or `sops_mac=`) becomes a random stub of the same
  length: every `ENC[...]` value and every armored age block is overwritten with random characters, so the
  file keeps its keys and layout but nothing in it can be decrypted. PGP, KMS and Vault files become random
  bytes.
- Files named `*.decrypted~*` or `*.sops.tmp.*` are removed from the history.
- Commit messages, authors, dates and all non-SOPS content are preserved. Commit SHAs change, from the
  first rewritten commit onward.

Nothing is decrypted and no value is printed. The script is safe to run again: a stub is never picked up twice.

The rewrite changes every commit SHA, so do it in one sitting and follow the steps in order.

## Before

1. Commit and push everything you want to keep, from every clone and worktree. A branch that is not on the
   remote is not rewritten and keeps the old history next to the new one.
2. Delete remote branches you no longer need. Each remaining branch is rewritten and force-pushed, and open
   pull requests based on them keep working but get new commit SHAs.
3. If branch protection forbids force pushes to `main`, allow them for the duration of the rewrite.
4. Optional: keep a rescue copy until you are sure. It holds the old ciphertext, so delete it when the
   rotation in [secrets-rotation.md](secrets-rotation.md) is done.
   ```bash
   git clone --mirror https://github.com/maksimkurb/home-ops.git /path/offline/home-ops-before-scrub.git
   ```

`git-filter-repo` must be installed (`/usr/bin/git-filter-repo`).

## Rewrite

Run everything in a fresh mirror clone, never in `~/Dev/home-ops`.

```bash
mkdir -p ~/scratch/home-ops-scrub && cd ~/scratch/home-ops-scrub
cp ~/Dev/home-ops/scripts/scrub-sops-history.py .
git clone --mirror https://github.com/maksimkurb/home-ops.git repo.git
cd repo.git
git for-each-ref --format='delete %(refname)' refs/pull | git update-ref --stdin

python3 ../scrub-sops-history.py scan      # lists the blobs that will be replaced
python3 ../scrub-sops-history.py rewrite
python3 ../scrub-sops-history.py verify    # must print "0 SOPS blobs to stub, 0 decrypted leftovers to drop"

git remote add origin https://github.com/maksimkurb/home-ops.git
git push --force origin 'refs/heads/*:refs/heads/*'
```

`git filter-repo` removes the `origin` remote, which is why it is added again before the push. The push
covers branches only: GitHub owns `refs/pull/*` and rejects writes to it.

## After

1. Check the remote from a clean clone:

   ```bash
   cd ~/scratch/home-ops-scrub
   git clone https://github.com/maksimkurb/home-ops.git verify
   cd verify && python3 ../scrub-sops-history.py verify
   ```

2. Replace every local clone, including `~/Dev/home-ops` and all worktrees. Save uncommitted work as a
   patch first; it applies to the new history because the content of `main` is the same.

   ```bash
   cd ~/Dev/home-ops
   git diff > ~/scratch/home-ops-scrub/uncommitted.patch
   ```

   Then delete the old directories and clone again. The old clone keeps the old objects in its reflog
   until it is garbage-collected, so deleting it is simpler than cleaning it.

3. Ask GitHub Support to remove the old commits from the repository, as described in
   [Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
   Until then the old commits stay reachable by their SHA on `github.com` and in the `refs/pull/*` of
   closed pull requests.

4. Delete `~/scratch/home-ops-scrub` and the rescue copy.

Flux needs nothing: it fetches the new `main` on its next reconciliation.

## What the Rewrite Does Not Fix

The rewrite removes the old ciphertext from this repository. It does not recall the copies that already
exist: the fork of the repository, every clone made before the rewrite, and the commits GitHub caches
until Support purges them. The rotation in [secrets-rotation.md](secrets-rotation.md) therefore stays
mandatory for every value that was ever stored in a SOPS file. The rewrite only stops the repository from
publishing the old ciphertext again.
