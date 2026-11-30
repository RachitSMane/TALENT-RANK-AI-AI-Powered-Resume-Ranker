# LEGACY (not used by app.py since v1.0.0): superseded by the talentrank/ package.
# Kept for reference; see docs/TECHNICAL_AUDIT.md for the issues found in this module.
from sklearn.feature_extraction.text import TfidfVectorizer

def vectorize(job_description, resumes):
    corpus = [job_description] + resumes

    vectorizer = TfidfVectorizer()

    vectors = vectorizer.fit_transform(corpus)

    return vectors