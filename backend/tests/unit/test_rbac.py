from app.models.users import Permission, Role, User


def make_user(*permissions: str, superuser: bool = False) -> User:
    role = Role(
        name="TestRole",
        permissions=[Permission(name=p) for p in permissions],
    )
    return User(email="test@example.com", is_superuser=superuser, roles=[role])


def test_permission_granted_through_role():
    user = make_user("indicators:read")
    assert user.has_permission("indicators:read")
    assert not user.has_permission("indicators:write")


def test_executive_is_read_only():
    executive = make_user("indicators:read", "reports:read")
    assert executive.has_permission("indicators:read")
    assert not executive.has_permission("indicators:write")
    assert not executive.has_permission("feeds:write")


def test_superuser_bypasses_permission_checks():
    admin = make_user(superuser=True)
    assert admin.has_permission("anything:at-all")


def test_role_names_property():
    user = make_user("alerts:read")
    assert user.role_names == ["TestRole"]
