# labelling

The screen a person uses to label the 60 cases fixed in `paper/preregistration.md`.

    python3 paper/labelling/select.py     # the sample, from the pre-registered rule
    python3 paper/labelling/build.py      # the record and the diff for each case, from the clones
    python3 paper/labelling/make_html.py  # the page, into docs/labelling/index.html

`docs/labelling/index.html` is one self-contained file: 72 screens (60 cases and 12 repeats),
no server, no login, no dependency, and it works offline after the first load. It saves every
answer in the browser as it goes, resumes where it stopped, and at the end prints the labels as
JSON to copy back. Nothing is sent anywhere.

What a screen shows: the repository and language, the dates, the change's subject, the revert's
subject and body, any pull request or issue the revert names, and the diff. What it does not
show: the tier, `catchable_by`, the truth line, anything a check says, or which screens are
repeats.

The two questions are the two fields the pre-registration fixes, and both are one tap:
`reason_accuracy` (accurate / partly / not a defect / cannot tell) and `catchable_by` (the
project's suite / a downstream suite / a static check / nothing, not a defect / cannot tell).
A case that cannot be decided from what is on the screen is skipped with a reason, and skips are
analysed as their own category.

`build.py` needs the clones for the ten repositories in the frame (`git clone --filter=blob:none`)
and a `GITHUB_TOKEN` for the pull-request and issue text. `make_html.py` needs neither.
