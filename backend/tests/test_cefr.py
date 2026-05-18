from llc.rag.cefr import tag_cefr


def test_short_simple_sentence_is_a1():
    assert tag_cefr("Hola, me llamo Ana.") == "A1"


def test_medium_sentence_is_a2_or_b1():
    assert tag_cefr("Todos los días me levanto temprano y desayuno café.") in ("A2", "B1")


def test_long_sentence_climbs_to_b2_or_higher():
    text = (
        "El año pasado, durante mis vacaciones de verano, viajé con mi familia "
        "por varios países de Europa, visitamos museos, comimos comida local y "
        "aprendimos mucho sobre historia y cultura."
    )
    assert tag_cefr(text) in ("B2", "C1", "C2")


def test_conditional_pushes_to_b1():
    assert tag_cefr("Yo viajaría a España.") in ("B1", "B2")


def test_past_subjunctive_pushes_to_b1():
    assert tag_cefr("Si tuviera tiempo, leería más.") in ("B1", "B2")


def test_subjunctive_trigger_word_pushes_to_b1():
    assert tag_cefr("Ojalá venga mañana.") in ("B1", "B2")


def test_empty_string_returns_a1():
    assert tag_cefr("") == "A1"


def test_only_punctuation_returns_a1():
    assert tag_cefr("¡!¿?...") == "A1"


# ---- French ------------------------------------------------------------


def test_french_short_simple_sentence_is_a1():
    assert tag_cefr("Bonjour, je m'appelle Ana.", language="fr") == "A1"


def test_french_medium_sentence_is_a2_or_b1():
    assert tag_cefr(
        "Tous les jours je me lève tôt et je prends un café.",
        language="fr",
    ) in ("A2", "B1")


def test_french_conditional_pushes_to_b1():
    # "voyagerais" — conditional 1sg. Short sentence, length would say A1.
    assert tag_cefr("Je voyagerais en France.", language="fr") in ("B1", "B2")


def test_french_subjunctive_trigger_pushes_to_b1():
    assert tag_cefr("Il faut que tu viennes.", language="fr") in ("B1", "B2")


def test_french_passe_compose_pushes_to_at_least_a2():
    # "j'ai mangé" — passé composé. Length alone would say A1.
    level = tag_cefr("J'ai mangé une pomme.", language="fr")
    assert level in ("A2", "B1")


def test_french_imparfait_subjonctif_pushes_to_b1():
    # "qu'il parlât" — distinctive -ât ending. Rare B2 construction.
    assert tag_cefr("Il fallait qu'il parlât.", language="fr") in ("B1", "B2")


def test_french_avoir_with_non_participle_does_not_false_match():
    # Regression guard: "il a très faim" — "a très" should NOT trigger the
    # perfect regex because "très" isn't a participle ending.
    assert tag_cefr("Il a très faim.", language="fr") == "A1"


def test_french_default_language_uses_spanish_patterns():
    # Without language= it defaults to "es", so French conditional won't be
    # detected; falls back to length-only A1.
    assert tag_cefr("Je voyagerais en France.") == "A1"


def test_unknown_language_falls_back_to_length_only():
    # German is unsupported; length-only should still work.
    short = tag_cefr("Ich bin müde.", language="de")
    assert short == "A1"
