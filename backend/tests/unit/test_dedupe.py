from app.services.dedupe import find_or_create_indicator, merge_count


def test_same_ioc_from_two_sources_is_one_indicator(db):
    first, created_first = find_or_create_indicator(
        db, value="185.220.101.34", itype="ip", source_name="feed-a"
    )
    db.commit()
    second, created_second = find_or_create_indicator(
        db, value="185.220.101.34", itype="ip", source_name="feed-b"
    )
    db.commit()

    assert created_first is True
    assert created_second is False
    assert first.id == second.id
    assert {source.source_name for source in second.sources} == {"feed-a", "feed-b"}
    assert merge_count(db) == 1


def test_same_value_different_type_is_distinct(db):
    ip, _ = find_or_create_indicator(db, value="1.2.3.4", itype="ip", source_name="a")
    other, created = find_or_create_indicator(db, value="1.2.3.4", itype="cve", source_name="a")
    db.commit()
    assert created is True
    assert ip.id != other.id


def test_repeat_source_is_not_duplicated(db):
    find_or_create_indicator(db, value="evil.com", itype="domain", source_name="feed-a")
    db.commit()
    indicator, created = find_or_create_indicator(
        db, value="evil.com", itype="domain", source_name="feed-a"
    )
    db.commit()
    assert created is False
    assert len(indicator.sources) == 1
