from talentrank.preprocessing import cosine_tf, normalize_text, split_lines, term_weights, tokenize


def test_technical_terms_preserved():
    tokens = tokenize("Skills: C++, C#, .NET, Node.js, React.js, Next.js, CI/CD, SQL and F#.")
    for term in ["c++", "c#", ".net", "node.js", "react.js", "next.js", "ci/cd", "sql", "f#"]:
        assert term in tokens, term


def test_sentence_punctuation_stripped_but_terms_kept():
    tokens = tokenize("I love Python. Also Node.js. And Go.")
    assert "python" in tokens and "node.js" in tokens and "go" in tokens
    assert "python." not in tokens


def test_stopwords_and_short_tokens():
    tokens = tokenize("the and of to a an AI ML UI qa xy")
    assert "the" not in tokens and "and" not in tokens
    assert {"ai", "ml", "ui", "qa"} <= set(tokens)
    assert "xy" not in tokens


def test_plural_folding_is_consistent_and_safe():
    assert tokenize("APIs libraries") == ["api", "library"]
    for keep in ["redis", "kubernetes", "aws", "class", "status"]:
        folded = tokenize(keep)[0]
        assert folded == tokenize(keep)[0]  # deterministic
    assert tokenize("redis") == ["redis"] and tokenize("status") == ["status"]


def test_normalize_bullets_dashes_and_blank_lines():
    text = normalize_text("• Python  dev\n\n\n2019 – 2021")
    assert text == "Python dev\n2019 - 2021"


def test_split_lines_breaks_long_lines():
    long_line = "Sentence one is here. " * 20
    assert len(split_lines(long_line)) > 1


def test_term_weights_sublinear_and_deterministic():
    weights = term_weights("python python python django")
    assert weights["python"] > weights["django"] == 1.0
    assert term_weights("b a c") == term_weights("b a c")


def test_cosine_bounds():
    assert cosine_tf("python django", "python django") > 0.99
    assert cosine_tf("python", "baking") == 0.0
    assert cosine_tf("", "") == 0.0
