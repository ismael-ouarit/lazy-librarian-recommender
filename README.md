# 📚 Lazy Librarian — Hybrid Book Recommender

A hybrid recommender system for a digital library, combining **collaborative
filtering** and **content-based filtering** to produce top-10 book
recommendations per user (Kaggle-style `MAP@10` task).

## Approach

The pipeline lives in [`lazy_librarian_recommender.ipynb`](lazy_librarian_recommender.ipynb):

1. **Data loading & cleaning** — load interactions and item metadata; fill
   missing authors and extract subjects from titles using **KeyBERT** when
   metadata is absent.
2. **Collaborative filtering** — **SVD matrix factorization** (the `surprise`
   library) trained on an 80/20 train/test split, evaluated with RMSE/MAE.
3. **Content-based filtering** — **SentenceTransformer** embeddings of each
   book's text features; per-user profiles built by mean-pooling the
   embeddings of books the user has borrowed.
4. **Hybrid scoring** — CF and content scores are min-max normalized and
   combined with a tunable weight (`cf_weight`).
5. **Evaluation** — `MAP@10` (Mean Average Precision at 10) implemented from
   scratch, swept across CF/content weights.
6. **Submission** — top-10 recommendations per user written to `submission.csv`.

### Data enrichment

[`fill_missing_data.py`](fill_missing_data.py) enriches `items.csv` via the
Google Books API (with retry/backoff, rate limiting, and logging), filling
missing author, ISBN, publisher, and subject fields.

## Data

Place the competition data in `kaggle_data/`:

| File | Description |
| --- | --- |
| `kaggle_data/interactions_train.csv` | User–item interactions (`u`, `i`, `t`) |
| `kaggle_data/items.csv` | Item metadata (Title, Author, ISBN, Publisher, Subjects) |
| `kaggle_data/sample_submission.csv` | Submission format template |

## Running

```bash
pip install -r requirements.txt
jupyter notebook lazy_librarian_recommender.ipynb
```

## Evaluation methodology

A single 80/20 train/test split is shared by **every** component — SVD, the
content-based user profiles, history lookups, and the `MAP@10` evaluation — so
held-out test interactions never leak into training or scoring. The models are
then **refit on the full dataset** only for generating the final submission
(standard train-on-everything-you-have practice for the real predictions).

## Next steps

- A **temporal** (or leave-last-out) split would reflect the task better than a
  random split, since interactions carry a timestamp.
- Compare the hybrid against a **popularity baseline** to justify the added
  complexity.
