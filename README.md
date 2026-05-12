# Instructions for Annotators

## Start the App

1. Clone the repository:

```bash
git clone <repo-url>
cd human-evals
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start the app:

```bash
streamlit run app.py
```

4. Open the local URL shown by Streamlit in your browser.

## How to Annotate

1. Log in using your assigned username in the format `person-<number>`, for example `person-7`.
2. Open each of your 5 paper tabs one by one.
3. Read the raw reviews on the left.
4. Compare them against the 4 anonymized model outputs on the right.
5. Use the dropdown menus to assign the models from best (`1st`) to weakest (`4th`).
6. Press `Save this paper` after finishing each paper.
7. You may revisit and edit any paper until final submit.
8. After all 5 papers are saved, press `Final Submit`.

## Final Step

After pressing `Final Submit`, email your annotation file to:

- Email: `yash.more@research.iiit.ac.in`
- Subject: `annotations`
- File: `results/person-<number>.json`
