from exceltranslator.cache import TranslationCache
from exceltranslator.providers import get_provider
from exceltranslator.service import TranslationService, split_text


def make_service(cache_path=None):
    return TranslationService(
        provider=get_provider("fake"), source_lang="auto", target_lang="en",
        cache=TranslationCache(cache_path),
    )


# -- split_text --------------------------------------------------------------
def test_split_text_short():
    assert split_text("hello", limit=100) == ["hello"]


def test_split_text_roundtrips_and_bounds():
    text = " ".join(f"word{i}" for i in range(1000))
    chunks = split_text(text, limit=50)
    assert all(len(c) <= 50 for c in chunks)
    assert "".join(chunks) == text


def test_split_text_hard_cut():
    text = "x" * 120
    assert [len(c) for c in split_text(text, limit=50)] == [50, 50, 20]


# -- cache -------------------------------------------------------------------
def test_cache_roundtrip(tmp_path):
    p = tmp_path / "c.json"
    c = TranslationCache(p)
    c.set("a", "b")
    c.save()
    assert TranslationCache(p).get("a") == "b"


# -- service -----------------------------------------------------------------
def test_translate_and_cache():
    svc = make_service()
    assert svc.translate("Hola") == "[en]Hola"
    assert svc.translate("Hola") == "[en]Hola"   # cache hit


def test_warm_is_correct_and_thread_safe():
    svc = make_service()
    inputs = [f"s{i % 50}" for i in range(500)]  # heavy duplication, 50 unique
    ticks = []
    svc.warm(inputs, max_workers=8, progress_callback=lambda d, t: ticks.append(d))
    for i in range(50):
        assert svc.translate(f"s{i}") == f"[en]s{i}"  # no cross-thread corruption
    assert ticks and ticks[-1] == 50


def test_persistent_cache_avoids_retranslation(tmp_path):
    p = tmp_path / "c.json"
    make_service(p).translate("Hola")  # writes into memory cache
    # reload from disk into a service whose provider would explode if used
    from exceltranslator.service import TranslationService
    from exceltranslator.providers import register_provider

    class Boom:
        name = "boom"
        def create_client(self, s, t):
            class C:
                def translate(self, text):
                    raise AssertionError("should have hit the cache")
            return C()
        def supported_languages(self):
            return {}

    register_provider(Boom())
    cache = TranslationCache(p)
    cache.set("Hola", "[en]Hola")  # emulate prior run persisted
    cache.save()
    svc = TranslationService(provider=get_provider("boom"), source_lang="auto",
                             target_lang="en", cache=TranslationCache(p))
    assert svc.translate("Hola") == "[en]Hola"
