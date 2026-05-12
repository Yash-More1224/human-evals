# Instructions for Annotators

## Start the App

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Start the app:

```bash
streamlit run app.py
```

3. Open the local URL shown by Streamlit in your browser.

## How to Annotate

1. Log in using your assigned username in the format `person-<number>`, for example `person-7`.
2. Read the raw reviews on the left.
3. Compare them against the 4 anonymized model outputs on the right.
4. Rank the models using unique ranks:
   - `1st` = best consolidation
   - `4th` = weakest consolidation
5. Use the paper selector, `Previous`, or `Next` to move between your 5 assigned papers.
6. You may revisit and edit any paper until final submit.
7. The app autosaves after every valid ranking.
8. After all 5 papers are complete, press `Final Submit`.

## Final Step

After pressing `Final Submit`, email your annotation file to:

- Email: `yash.more@research.iiit.ac.in`
- Subject: `annotations`
- File: `results/person-<number>.json`
