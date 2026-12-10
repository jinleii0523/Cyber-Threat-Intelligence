from app.services.normalise import defang, detect_type, normalise_indicator


def test_defang_common_forms():
    assert defang("hxxp://evil[.]com/a") == "http://evil.com/a"
    assert defang("evil(.)com") == "evil.com"


def test_detects_common_types():
    assert detect_type("1.2.3.4").value == "ip"
    assert detect_type("example.com").value == "domain"
    assert detect_type("https://example.com/x").value == "url"
    assert detect_type("d41d8cd98f00b204e9800998ecf8427e").value == "hash"
    assert detect_type("user@example.com").value == "email"
    assert detect_type("CVE-2024-1234").value == "cve"


def test_normalise_ip_canonicalises_ipv6():
    itype, value = normalise_indicator("2001:0db8::1")
    assert itype == "ip"
    assert value == "2001:db8::1"


def test_normalise_url_from_defanged():
    assert normalise_indicator("hxxps://Evil[.]COM/path?q=1") == (
        "url",
        "https://evil.com/path?q=1",
    )


def test_normalise_hash_lowercases():
    assert normalise_indicator("D41D8CD98F00B204E9800998ECF8427E") == (
        "hash",
        "d41d8cd98f00b204e9800998ecf8427e",
    )


def test_normalise_cve_is_uppercase():
    assert normalise_indicator("cve-2024-1234") == ("cve", "CVE-2024-1234")


def test_normalise_rejects_garbage():
    assert normalise_indicator("not an indicator") is None
    assert normalise_indicator("") is None


def test_declared_type_is_corrected_by_detection():
    itype, value = normalise_indicator("1.2.3.4", declared_type="domain")
    assert itype == "ip"
    assert value == "1.2.3.4"
