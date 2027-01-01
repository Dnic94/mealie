"""Integration tests for the Tag Groups feature.

Tests cover:
- Tag group CRUD (create, read, update, delete, get by slug)
- Tag group assignment: assign tag_group_id to a tag, verify it's returned
- Cascade delete: deleting a group sets tag_group_id to null (ungrouped)
- Recipe filter: ?tagGroups=<id> (OR mode) and ?tagGroups=<id>&requireAllTagGroups=true (AND mode)
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

TAG_GROUPS_BASE = "/api/organizers/tag-groups"
TAGS_BASE = "/api/organizers/tags"


def tag_groups_item(item_id: str) -> str:
    return f"{TAG_GROUPS_BASE}/{item_id}"


def tag_groups_slug(slug: str) -> str:
    return f"{TAG_GROUPS_BASE}/slug/{slug}"


def tags_item(item_id: str) -> str:
    return f"{TAGS_BASE}/{item_id}"


# ==============================================================================
# Tag Group CRUD


def test_tag_group_create_and_read(api_client: TestClient, unique_user: TestUser) -> None:
    name = random_string(10)
    data = {"name": name, "color": "#ff0000", "position": 5}

    response = api_client.post(TAG_GROUPS_BASE, json=data, headers=unique_user.token)
    assert response.status_code == 201

    created = response.json()
    group_id = created["id"]
    assert created["name"] == name
    assert created["color"] == "#ff0000"
    assert created["position"] == 5
    assert "slug" in created

    # Read back by ID
    response = api_client.get(tag_groups_item(group_id), headers=unique_user.token)
    assert response.status_code == 200
    item = response.json()
    assert item["id"] == group_id
    assert item["name"] == name

    # Cleanup
    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_tag_group_update(api_client: TestClient, unique_user: TestUser) -> None:
    response = api_client.post(
        TAG_GROUPS_BASE,
        json={"name": random_string(10), "color": "#aabbcc", "position": 0},
        headers=unique_user.token,
    )
    assert response.status_code == 201
    group_id = response.json()["id"]

    new_name = random_string(10)
    response = api_client.put(
        tag_groups_item(group_id),
        json={"name": new_name, "color": "#112233", "position": 3},
        headers=unique_user.token,
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["name"] == new_name
    assert updated["color"] == "#112233"
    assert updated["position"] == 3

    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_tag_group_delete(api_client: TestClient, unique_user: TestUser) -> None:
    response = api_client.post(
        TAG_GROUPS_BASE,
        json={"name": random_string(10)},
        headers=unique_user.token,
    )
    assert response.status_code == 201
    group_id = response.json()["id"]

    response = api_client.delete(tag_groups_item(group_id), headers=unique_user.token)
    assert response.status_code == 204

    response = api_client.get(tag_groups_item(group_id), headers=unique_user.token)
    assert response.status_code == 404


def test_tag_group_get_by_slug(api_client: TestClient, unique_user: TestUser) -> None:
    name = random_string(10)
    response = api_client.post(TAG_GROUPS_BASE, json={"name": name}, headers=unique_user.token)
    assert response.status_code == 201
    created = response.json()
    group_id = created["id"]
    slug = created["slug"]

    response = api_client.get(tag_groups_slug(slug), headers=unique_user.token)
    assert response.status_code == 200
    item = response.json()
    assert item["id"] == group_id
    assert item["slug"] == slug

    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_tag_group_list(api_client: TestClient, unique_user: TestUser) -> None:
    created_ids = []
    for _ in range(3):
        response = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        assert response.status_code == 201
        created_ids.append(response.json()["id"])

    response = api_client.get(TAG_GROUPS_BASE, headers=unique_user.token)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    returned_ids = {item["id"] for item in data["items"]}
    for gid in created_ids:
        assert gid in returned_ids

    for gid in created_ids:
        api_client.delete(tag_groups_item(gid), headers=unique_user.token)


def test_tag_group_summary_includes_tags(api_client: TestClient, unique_user: TestUser) -> None:
    """GET /tag-groups/{id} returns the tags belonging to the group."""
    group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert group_resp.status_code == 201
    group_id = group_resp.json()["id"]

    # Create a tag and assign it to the group
    tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert tag_resp.status_code == 201
    tag = tag_resp.json()
    tag_id = tag["id"]

    # Update the tag with tagGroupId
    update_payload = {**tag, "tagGroupId": group_id}
    response = api_client.put(tags_item(tag_id), json=update_payload, headers=unique_user.token)
    assert response.status_code == 200

    # Fetch the group summary
    response = api_client.get(tag_groups_item(group_id), headers=unique_user.token)
    assert response.status_code == 200
    summary = response.json()
    tag_ids_in_group = [t["id"] for t in summary.get("tags", [])]
    assert tag_id in tag_ids_in_group

    # Cleanup
    api_client.delete(tags_item(tag_id), headers=unique_user.token)
    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


# ==============================================================================
# Tag group assignment


def test_tag_group_id_saved_and_returned(api_client: TestClient, unique_user: TestUser) -> None:
    """Assigning a tagGroupId to a tag is persisted and returned by GET."""
    group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert group_resp.status_code == 201
    group_id = group_resp.json()["id"]

    tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert tag_resp.status_code == 201
    tag = tag_resp.json()
    tag_id = tag["id"]

    # Update tag: assign group
    update_payload = {**tag, "tagGroupId": group_id}
    put_resp = api_client.put(tags_item(tag_id), json=update_payload, headers=unique_user.token)
    assert put_resp.status_code == 200
    assert put_resp.json().get("tagGroupId") == group_id

    # Verify GET returns tagGroupId
    get_resp = api_client.get(tags_item(tag_id), headers=unique_user.token)
    assert get_resp.status_code == 200
    assert get_resp.json().get("tagGroupId") == group_id

    # Cleanup
    api_client.delete(tags_item(tag_id), headers=unique_user.token)
    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_tag_group_id_can_be_cleared(api_client: TestClient, unique_user: TestUser) -> None:
    """Setting tagGroupId to null removes the tag from its group."""
    group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert group_resp.status_code == 201
    group_id = group_resp.json()["id"]

    tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert tag_resp.status_code == 201
    tag = tag_resp.json()
    tag_id = tag["id"]

    # Assign to group
    api_client.put(tags_item(tag_id), json={**tag, "tagGroupId": group_id}, headers=unique_user.token)

    # Clear group assignment
    put_resp = api_client.put(tags_item(tag_id), json={**tag, "tagGroupId": None}, headers=unique_user.token)
    assert put_resp.status_code == 200

    get_resp = api_client.get(tags_item(tag_id), headers=unique_user.token)
    assert get_resp.status_code == 200
    assert get_resp.json().get("tagGroupId") is None

    # Cleanup
    api_client.delete(tags_item(tag_id), headers=unique_user.token)
    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


# ==============================================================================
# Cascade delete


def test_cascade_delete_group_ungroups_tags(api_client: TestClient, unique_user: TestUser) -> None:
    """Deleting a tag group sets tag_group_id to NULL on all its tags."""
    group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert group_resp.status_code == 201
    group_id = group_resp.json()["id"]

    # Create two tags and assign them to the group
    tag_ids = []
    for _ in range(2):
        tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        assert tag_resp.status_code == 201
        tag = tag_resp.json()
        tag_id = tag["id"]
        api_client.put(tags_item(tag_id), json={**tag, "tagGroupId": group_id}, headers=unique_user.token)
        tag_ids.append(tag_id)

    # Delete the group
    del_resp = api_client.delete(tag_groups_item(group_id), headers=unique_user.token)
    assert del_resp.status_code == 204

    # Tags must still exist but with tagGroupId == null
    for tag_id in tag_ids:
        get_resp = api_client.get(tags_item(tag_id), headers=unique_user.token)
        assert get_resp.status_code == 200
        assert get_resp.json().get("tagGroupId") is None

    # Cleanup tags
    for tag_id in tag_ids:
        api_client.delete(tags_item(tag_id), headers=unique_user.token)


# ==============================================================================
# Recipe filter


def _create_recipe_with_tags(
    api_client: TestClient,
    user: TestUser,
    tag_ids: list[str],
    group_id: str,
) -> str:
    """Helper: create a recipe and assign the given tags to it. Returns the slug."""
    # Fetch the actual tag data (name/slug) so the recipe update links correctly
    tags_payload = []
    for tid in tag_ids:
        tag_resp = api_client.get(tags_item(tid), headers=user.token)
        assert tag_resp.status_code == 200
        t = tag_resp.json()
        tags_payload.append({"id": t["id"], "groupId": t["groupId"], "name": t["name"], "slug": t["slug"]})

    recipe_resp = api_client.post(api_routes.recipes, json={"name": random_string(10)}, headers=user.token)
    assert recipe_resp.status_code == 201
    slug = recipe_resp.json()

    recipe_resp = api_client.get(api_routes.recipes_slug(slug), headers=user.token)
    assert recipe_resp.status_code == 200
    recipe = recipe_resp.json()

    recipe["tags"] = tags_payload
    put_resp = api_client.put(api_routes.recipes_slug(slug), json=recipe, headers=user.token)
    assert put_resp.status_code == 200

    return slug


def test_recipe_filter_by_tag_group_or_mode(api_client: TestClient, unique_user: TestUser) -> None:
    """GET /api/recipes?tagGroups=<id> returns only recipes that have at least one tag from the group."""
    group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    assert group_resp.status_code == 201
    group_id = group_resp.json()["id"]

    # Create two tags in the group
    tag_ids = []
    for _ in range(2):
        tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        assert tag_resp.status_code == 201
        tag = tag_resp.json()
        tag_id = tag["id"]
        api_client.put(tags_item(tag_id), json={**tag, "tagGroupId": group_id}, headers=unique_user.token)
        tag_ids.append(tag_id)

    # Recipe A: has tag[0] (in group)
    # Recipe B: has tag[1] (in group)
    # Recipe C: no tags from this group
    slug_a = _create_recipe_with_tags(api_client, unique_user, [tag_ids[0]], unique_user.group_id)
    slug_b = _create_recipe_with_tags(api_client, unique_user, [tag_ids[1]], unique_user.group_id)
    slug_c_resp = api_client.post(api_routes.recipes, json={"name": random_string(10)}, headers=unique_user.token)
    assert slug_c_resp.status_code == 201
    slug_c = slug_c_resp.json()

    # Filter by tag group — OR mode (default)
    filter_resp = api_client.get(
        api_routes.recipes,
        params={"tagGroups": group_id, "perPage": -1},
        headers=unique_user.token,
    )
    assert filter_resp.status_code == 200
    result = filter_resp.json()
    returned_slugs = {r["slug"] for r in result["items"]}

    assert slug_a in returned_slugs
    assert slug_b in returned_slugs
    assert slug_c not in returned_slugs

    # Cleanup
    for slug in [slug_a, slug_b, slug_c]:
        api_client.delete(api_routes.recipes_slug(slug), headers=unique_user.token)
    for tag_id in tag_ids:
        api_client.delete(tags_item(tag_id), headers=unique_user.token)
    api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_recipe_filter_by_multiple_tag_groups_and_mode(api_client: TestClient, unique_user: TestUser) -> None:
    """?tagGroups=A&tagGroups=B&requireAllTagGroups=true returns recipes with tags from BOTH groups."""
    group_ids = []
    tag_ids_per_group: list[list[str]] = []

    for _ in range(2):
        group_resp = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        assert group_resp.status_code == 201
        group_id = group_resp.json()["id"]
        group_ids.append(group_id)

        tag_resp = api_client.post(TAGS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        assert tag_resp.status_code == 201
        tag = tag_resp.json()
        tag_id = tag["id"]
        api_client.put(tags_item(tag_id), json={**tag, "tagGroupId": group_id}, headers=unique_user.token)
        tag_ids_per_group.append([tag_id])

    # Recipe A: tags from both groups
    slug_both = _create_recipe_with_tags(
        api_client,
        unique_user,
        [tag_ids_per_group[0][0], tag_ids_per_group[1][0]],
        unique_user.group_id,
    )
    # Recipe B: tag from group[0] only
    slug_one = _create_recipe_with_tags(api_client, unique_user, [tag_ids_per_group[0][0]], unique_user.group_id)

    # AND mode: only slug_both should appear
    filter_resp = api_client.get(
        api_routes.recipes,
        params={
            "tagGroups": group_ids,
            "requireAllTagGroups": "true",
            "perPage": -1,
        },
        headers=unique_user.token,
    )
    assert filter_resp.status_code == 200
    result = filter_resp.json()
    returned_slugs = {r["slug"] for r in result["items"]}

    assert slug_both in returned_slugs
    assert slug_one not in returned_slugs

    # OR mode: both slugs should appear
    or_resp = api_client.get(
        api_routes.recipes,
        params={"tagGroups": group_ids, "perPage": -1},
        headers=unique_user.token,
    )
    assert or_resp.status_code == 200
    or_slugs = {r["slug"] for r in or_resp.json()["items"]}
    assert slug_both in or_slugs
    assert slug_one in or_slugs

    # Cleanup
    for slug in [slug_both, slug_one]:
        api_client.delete(api_routes.recipes_slug(slug), headers=unique_user.token)
    for tag_list in tag_ids_per_group:
        for tag_id in tag_list:
            api_client.delete(tags_item(tag_id), headers=unique_user.token)
    for group_id in group_ids:
        api_client.delete(tag_groups_item(group_id), headers=unique_user.token)


def test_recipe_query_filter_by_tag_group(api_client: TestClient, unique_user: TestUser) -> None:
    """The recipe explorer filters tag groups through queryFilter instead of the tagGroups param."""
    group_ids = []
    tags = []
    for _ in range(2):
        response = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
        group_ids.append(response.json()["id"])
        response = api_client.post(
            TAGS_BASE, json={"name": random_string(10), "tagGroupId": group_ids[-1]}, headers=unique_user.token
        )
        tags.append(response.json())

    first = _create_recipe_with_tags(api_client, unique_user, [tags[0]["id"]], unique_user.group_id)
    both = _create_recipe_with_tags(api_client, unique_user, [tag["id"] for tag in tags], unique_user.group_id)
    neither = _create_recipe_with_tags(api_client, unique_user, [], unique_user.group_id)

    def search(operator: str, ids: list[str]) -> set[str]:
        values = ", ".join(f'"{group_id}"' for group_id in ids)
        response = api_client.get(
            api_routes.recipes,
            params={"queryFilter": f"tags.tag_group_id {operator} [{values}]", "perPage": -1},
            headers=unique_user.token,
        )
        assert response.status_code == 200
        return {recipe["slug"] for recipe in response.json()["items"]}

    assert search("IN", group_ids[:1]) == {first, both}
    assert search("CONTAINS ALL", group_ids) == {both}

    excluded = search("NOT IN", group_ids[:1])
    assert neither in excluded
    assert not {first, both} & excluded


def test_public_tag_groups(api_client: TestClient, unique_user: TestUser) -> None:
    group = unique_user.repos.groups.get_one(unique_user.group_id)
    assert group and group.preferences
    group.preferences.private_group = False
    unique_user.repos.group_preferences.update(group.id, group.preferences)

    response = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    group_id = response.json()["id"]

    response = api_client.get(api_routes.explore_groups_group_slug_organizers_tag_groups(group.slug))
    assert response.status_code == 200
    assert group_id in {item["id"] for item in response.json()["items"]}


# ==============================================================================
# Validation


def test_tag_group_duplicate_name_conflicts(api_client: TestClient, unique_user: TestUser) -> None:
    data = {"name": random_string(10)}
    other = {"name": random_string(10)}
    assert api_client.post(TAG_GROUPS_BASE, json=data, headers=unique_user.token).status_code == 201
    response = api_client.post(TAG_GROUPS_BASE, json=other, headers=unique_user.token)
    assert response.status_code == 201

    assert api_client.post(TAG_GROUPS_BASE, json=data, headers=unique_user.token).status_code == 409
    response = api_client.put(tag_groups_item(response.json()["id"]), json=data, headers=unique_user.token)
    assert response.status_code == 409


def test_tag_group_update_unknown_id(api_client: TestClient, unique_user: TestUser) -> None:
    response = api_client.put(tag_groups_item(str(uuid4())), json={"name": random_string()}, headers=unique_user.token)
    assert response.status_code == 404


def test_tag_group_search(api_client: TestClient, unique_user: TestUser) -> None:
    names = [random_string(20), random_string(20)]
    for name in names:
        api_client.post(TAG_GROUPS_BASE, json={"name": name}, headers=unique_user.token)

    response = api_client.get(TAG_GROUPS_BASE, params={"search": names[0]}, headers=unique_user.token)
    assert response.status_code == 200
    assert [item["name"] for item in response.json()["items"]] == [names[0]]


@pytest.mark.parametrize("color", ["notacolor", "#12", "#12345", "red; background: url(x)"])
def test_tag_group_rejects_invalid_color(api_client: TestClient, unique_user: TestUser, color: str) -> None:
    data = {"name": random_string(10), "color": color}
    assert api_client.post(TAG_GROUPS_BASE, json=data, headers=unique_user.token).status_code == 422


@pytest.mark.parametrize("color, expected", [("#abc", "#abc"), ("#4CAF50FF", "#4CAF50FF"), ("", None), (None, None)])
def test_tag_group_accepts_valid_color(
    api_client: TestClient, unique_user: TestUser, color: str | None, expected: str | None
) -> None:
    data = {"name": random_string(10), "color": color}
    response = api_client.post(TAG_GROUPS_BASE, json=data, headers=unique_user.token)
    assert response.status_code == 201
    assert response.json()["color"] == expected


def test_tag_rejects_tag_group_of_other_group(
    api_client: TestClient, unique_user: TestUser, unique_user_fn_scoped: TestUser
) -> None:
    other = unique_user_fn_scoped
    response = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10)}, headers=unique_user.token)
    foreign_id = response.json()["id"]

    data = {"name": random_string(10), "tagGroupId": foreign_id}
    assert api_client.post(TAGS_BASE, json=data, headers=other.token).status_code == 404

    tag = api_client.post(TAGS_BASE, json={"name": data["name"]}, headers=other.token).json()
    assert api_client.put(tags_item(tag["id"]), json=data, headers=other.token).status_code == 404


# ==============================================================================
# Rules


def _rule_group(api_client: TestClient, user: TestUser, tag_count: int = 2, **rules: bool) -> tuple[dict, list[dict]]:
    response = api_client.post(TAG_GROUPS_BASE, json={"name": random_string(10), **rules}, headers=user.token)
    assert response.status_code == 201
    group = response.json()
    tags = [
        api_client.post(
            TAGS_BASE, json={"name": random_string(10), "tagGroupId": group["id"]}, headers=user.token
        ).json()
        for _ in range(tag_count)
    ]
    return group, tags


def _recipe(api_client: TestClient, user: TestUser, tags: list[dict]) -> dict:
    slug = api_client.post("/api/recipes", json={"name": random_string(10)}, headers=user.token).json()
    response = api_client.patch(f"/api/recipes/{slug}", json={"tags": tags}, headers=user.token)
    assert response.status_code == 200
    return response.json()


def _tag_ids(api_client: TestClient, user: TestUser, slug: str) -> set[str]:
    return {t["id"] for t in api_client.get(f"/api/recipes/{slug}", headers=user.token).json()["tags"]}


def test_tag_group_rules_default_off_and_round_trip(api_client: TestClient, unique_user: TestUser) -> None:
    group, _ = _rule_group(api_client, unique_user, 0)
    assert (group["required"], group["singleChoice"]) == (False, False)

    response = api_client.put(
        tag_groups_item(group["id"]),
        json={"name": group["name"], "required": True, "singleChoice": True},
        headers=unique_user.token,
    )
    assert (response.json()["required"], response.json()["singleChoice"]) == (True, True)


@pytest.mark.parametrize("method", ["put", "patch"])
def test_single_choice_group(api_client: TestClient, unique_user: TestUser, method: str) -> None:
    group, (first, second) = _rule_group(api_client, unique_user, singleChoice=True)
    recipe = _recipe(api_client, unique_user, [first])
    url = f"/api/recipes/{recipe['slug']}"
    send = getattr(api_client, method)

    response = send(url, json={**recipe, "tags": [first, second]}, headers=unique_user.token)
    assert response.status_code == 400
    assert group["name"] in response.json()["detail"]["message"]

    # a tag given by name only is the same tag
    by_name = [{"name": first["name"]}, {"name": second["name"]}]
    assert send(url, json={**recipe, "tags": by_name}, headers=unique_user.token).status_code == 400

    assert send(url, json={**recipe, "tags": [second]}, headers=unique_user.token).status_code == 200
    assert _tag_ids(api_client, unique_user, recipe["slug"]) == {second["id"]}


@pytest.mark.parametrize("method", ["put", "patch"])
def test_required_group(api_client: TestClient, unique_user: TestUser, method: str) -> None:
    group, (first, second) = _rule_group(api_client, unique_user, required=True)
    recipe = _recipe(api_client, unique_user, [first, second])
    url = f"/api/recipes/{recipe['slug']}"
    send = getattr(api_client, method)

    response = send(url, json={**recipe, "tags": []}, headers=unique_user.token)
    assert response.status_code == 400
    assert group["name"] in response.json()["detail"]["message"]
    assert send(url, json={**recipe, "tags": [second]}, headers=unique_user.token).status_code == 200


def test_rules_allow_updates_to_recipes_that_predate_them(api_client: TestClient, unique_user: TestUser) -> None:
    group, tags = _rule_group(api_client, unique_user, 3)
    untagged = _recipe(api_client, unique_user, [])
    overfull = _recipe(api_client, unique_user, tags[:2])
    rules = {"name": group["name"], "required": True, "singleChoice": True}
    api_client.put(tag_groups_item(group["id"]), json=rules, headers=unique_user.token)

    for recipe in (untagged, overfull):
        body = {**recipe, "description": "changed"}
        response = api_client.put(f"/api/recipes/{recipe['slug']}", json=body, headers=unique_user.token)
        assert response.status_code == 200

    response = api_client.patch(f"/api/recipes/{overfull['slug']}", json={"tags": tags}, headers=unique_user.token)
    assert response.status_code == 400


def test_update_many_reports_rule_violation(api_client: TestClient, unique_user: TestUser) -> None:
    _, tags = _rule_group(api_client, unique_user, singleChoice=True)
    recipe = _recipe(api_client, unique_user, tags[:1])
    for send in (api_client.put, api_client.patch):
        response = send("/api/recipes", json=[{**recipe, "tags": tags}], headers=unique_user.token)
        assert response.status_code == 400


def test_bulk_tag_replaces_tag_in_single_choice_group(api_client: TestClient, unique_user: TestUser) -> None:
    _, (first, second) = _rule_group(api_client, unique_user, singleChoice=True)
    _, (other, _) = _rule_group(api_client, unique_user)
    recipe = _recipe(api_client, unique_user, [first, other])
    url = "/api/recipes/bulk-actions/tag"

    body = {"recipes": [recipe["slug"]], "tags": [second]}
    assert api_client.post(url, json=body, headers=unique_user.token).status_code == 200
    assert _tag_ids(api_client, unique_user, recipe["slug"]) == {second["id"], other["id"]}

    body["tags"] = [first, second]
    assert api_client.post(url, json=body, headers=unique_user.token).status_code == 400
    assert _tag_ids(api_client, unique_user, recipe["slug"]) == {second["id"], other["id"]}


def test_query_filter_finds_recipes_without_a_tag_of_a_group(api_client: TestClient, unique_user: TestUser) -> None:
    group, (first, _) = _rule_group(api_client, unique_user, required=True)
    tagged = _recipe(api_client, unique_user, [first])
    untagged = _recipe(api_client, unique_user, [])

    params = {"queryFilter": f'tags.tag_group_id NOT IN ["{group["id"]}"]', "perPage": -1}
    items = api_client.get("/api/recipes", params=params, headers=unique_user.token).json()["items"]
    ids = {r["id"] for r in items}
    assert untagged["id"] in ids
    assert tagged["id"] not in ids
