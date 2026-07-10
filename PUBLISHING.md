# How to publish (one-time, ~15 min)

You run these; they need your GitHub/PyPI accounts. Nothing here transmits any
private data. Confirm `thresholds_private.py` does NOT exist in this folder
before pushing (it is git-ignored, but check once):

    ls src/cornercore_scan/thresholds_private.py   # should say "No such file"

## 1. Put it on GitHub

    cd cornercore_scan
    git init
    git add .
    git status                 # verify no thresholds_private.py is staged
    git commit -m "cornercore-scan 0.1.0"
    git branch -M main

Create an empty repo at github.com/CornerCore-AI/cornercore-scan (no README),
then:

    git remote add origin https://github.com/CornerCore-AI/cornercore-scan.git
    git push -u origin main

CI runs automatically. Stars, forks, and clone counts appear under the repo's
Insights tab. That is your usage signal, no server needed.

## 2. (Optional) Publish to PyPI for download counts

    pip install build twine
    python -m build                       # creates dist/
    twine upload dist/*                    # needs a PyPI account + token

Then anyone can `pip install cornercore-scan`, and PyPI shows download stats.

## 3. What people run

    pip install cornercore-scan           # (after PyPI) or: pip install -e .
    cornercore-scan /path/to/adapter
    cornercore-scan /path/to/many --batch

## Adding unpublished coverage later (stays private)

Put new-family thresholds in `src/cornercore_scan/thresholds_private.py`. It is
git-ignored, so it works on your machine and never reaches the public repo.
