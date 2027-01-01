from collections.abc import Generator
from datetime import date, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from mealie.schema.meal_plan.new_meal import PlanEntryOut, PlanEntrySave, PlanEntryType
from mealie.schema.meal_plan.plan_quotas import PlanQuotaOut, PlanQuotaSave
from mealie.schema.meal_plan.plan_rules import PlanRulesDay, PlanRulesSave, PlanRulesType
from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.recipe_organizers import TagOut, TagSave
from mealie.schema.recipe.recipe_tag_group import TagGroupSave
from mealie.services.household_services.mealplan_quota_service import get_week_start
from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

SUNDAY = date(2023, 2, 19)
"""The default household preference starts weeks on Sunday"""


@pytest.fixture(autouse=True)
def clean_up(unique_user: TestUser, h2_user: TestUser) -> Generator[None]:
    yield
    for user in (unique_user, h2_user):
        for repo in (user.repos.meal_plan_quotas, user.repos.group_meal_plan_rules, user.repos.meals):
            repo.delete_many([item.id for item in repo.get_all()])


def create_tag(user: TestUser, tag_group_id: UUID | None = None) -> TagOut:
    return user.repos.tags.create(
        TagSave(name=random_string(), group_id=UUID(user.group_id), tag_group_id=tag_group_id)
    )


def create_recipe(user: TestUser, *tags: TagOut) -> RecipeOut:
    return user.repos.recipes.create(
        RecipeDraft(user_id=user.user_id, group_id=UUID(user.group_id), name=random_string(), tags=list(tags))
    )


def tag_filter(*tags: TagOut) -> str:
    return f"tags.id IN [{','.join(str(tag.id) for tag in tags)}]"


def create_quota(
    user: TestUser,
    query_filter: str,
    min_count: int | None = None,
    max_count: int | None = None,
    entry_type: PlanRulesType = PlanRulesType.unset,
) -> PlanQuotaOut:
    return user.repos.meal_plan_quotas.create(
        PlanQuotaSave(
            name=random_string(),
            query_filter_string=query_filter,
            min_count=min_count,
            max_count=max_count,
            entry_type=entry_type,
            group_id=UUID(user.group_id),
            household_id=UUID(user.household_id),
        )
    )


def plan(
    user: TestUser,
    recipe: RecipeOut,
    day: date,
    entry_type: PlanEntryType = PlanEntryType.dinner,
    end_date: date | None = None,
) -> PlanEntryOut:
    return user.repos.meals.create(
        PlanEntrySave(
            date=day,
            end_date=end_date,
            entry_type=entry_type,
            recipe_id=recipe.id,
            group_id=UUID(user.group_id),
            user_id=user.user_id,
        )
    )


def get_status(api_client: TestClient, user: TestUser, start: date, end: date) -> list[dict]:
    response = api_client.get(
        api_routes.households_mealplans_quotas_status,
        params={"start_date": str(start), "end_date": str(end)},
        headers=user.token,
    )
    assert response.status_code == 200
    return response.json()


def random_meal(api_client: TestClient, user: TestUser, day: date, **fields):
    payload = {"date": str(day), "entryType": "dinner", **fields}
    return api_client.post(api_routes.households_mealplans_random, json=payload, headers=user.token)


def test_quota_crud(api_client: TestClient, unique_user: TestUser):
    tag = create_tag(unique_user)
    payload = {"name": " Fish ", "queryFilterString": tag_filter(tag), "minCount": 2}
    response = api_client.post(api_routes.households_mealplans_quotas, json=payload, headers=unique_user.token)
    assert response.status_code == 201
    quota = response.json()
    assert quota["name"] == "Fish"
    assert quota["entryType"] == "unset"
    assert (quota["minCount"], quota["maxCount"]) == (2, None)
    assert quota["householdId"] == unique_user.household_id
    assert quota["queryFilter"]["parts"][0]["value"] == [str(tag.id)]

    item_route = api_routes.households_mealplans_quotas_item_id(quota["id"])
    response = api_client.put(
        item_route,
        json={**payload, "name": "Meat", "minCount": None, "maxCount": 0, "entryType": "dinner"},
        headers=unique_user.token,
    )
    assert response.status_code == 200

    quota = api_client.get(item_route, headers=unique_user.token).json()
    assert quota["name"] == "Meat"
    assert quota["entryType"] == "dinner"
    assert (quota["minCount"], quota["maxCount"]) == (None, 0)

    response = api_client.get(api_routes.households_mealplans_quotas, headers=unique_user.token)
    assert [item["id"] for item in response.json()["items"]] == [quota["id"]]

    assert api_client.delete(item_route, headers=unique_user.token).status_code == 200
    assert api_client.get(item_route, headers=unique_user.token).status_code == 404


@pytest.mark.parametrize(
    "fields",
    [
        {"minCount": None},
        {"minCount": 3, "maxCount": 2},
        {"minCount": 0},
        {"maxCount": -1},
        {"name": "  "},
        {"queryFilterString": ""},
        {"queryFilterString": 'badfield = "badvalue"'},
    ],
    ids=["no count", "min above max", "min zero", "negative max", "blank name", "no filter", "invalid filter"],
)
def test_quota_validation(api_client: TestClient, unique_user: TestUser, fields: dict):
    payload = {"name": "Quota", "queryFilterString": 'name = "x"', "minCount": 1, **fields}
    response = api_client.post(api_routes.households_mealplans_quotas, json=payload, headers=unique_user.token)
    assert response.status_code == 422


def test_quotas_are_scoped_to_household(api_client: TestClient, unique_user: TestUser, h2_user: TestUser):
    tag = create_tag(unique_user)
    quota = create_quota(unique_user, tag_filter(tag), min_count=1)
    plan(h2_user, create_recipe(unique_user, tag), SUNDAY)
    payload = {"name": "Moved", "queryFilterString": tag_filter(tag), "minCount": 1}

    item_route = api_routes.households_mealplans_quotas_item_id(quota.id)
    assert api_client.get(item_route, headers=h2_user.token).status_code == 404
    assert api_client.put(item_route, json=payload, headers=h2_user.token).status_code == 404
    assert api_client.delete(item_route, headers=h2_user.token).status_code == 404

    assert get_status(api_client, h2_user, SUNDAY, SUNDAY)[0]["quotas"] == []
    # meals planned by another household don't count
    assert get_status(api_client, unique_user, SUNDAY, SUNDAY)[0]["quotas"][0]["count"] == 0


@pytest.mark.parametrize(
    "day, first_day_of_week, expected",
    [
        (date(2023, 2, 25), 0, date(2023, 2, 19)),
        (date(2023, 2, 19), 0, date(2023, 2, 19)),
        (date(2023, 2, 19), 1, date(2023, 2, 13)),
        (date(2023, 2, 20), 1, date(2023, 2, 20)),
        (date(2023, 2, 24), 6, date(2023, 2, 18)),
    ],
)
def test_get_week_start(day: date, first_day_of_week: int, expected: date):
    assert get_week_start(day, first_day_of_week) == expected


def test_status_counts_by_week(api_client: TestClient, unique_user: TestUser, h2_user: TestUser):
    tag_group = unique_user.repos.tag_groups.create(
        TagGroupSave(name=random_string(), group_id=UUID(unique_user.group_id))
    )
    tag = create_tag(unique_user, tag_group.id)
    recipe = create_recipe(unique_user, tag)
    other_household_recipe = create_recipe(h2_user, tag)
    untagged = create_recipe(unique_user)
    next_sunday = SUNDAY + timedelta(weeks=1)

    plan(unique_user, recipe, SUNDAY)
    plan(unique_user, recipe, SUNDAY + timedelta(days=6), PlanEntryType.lunch)
    plan(unique_user, other_household_recipe, SUNDAY, end_date=SUNDAY + timedelta(days=6))
    plan(unique_user, untagged, SUNDAY)
    plan(unique_user, recipe, next_sunday)
    plan(unique_user, recipe, SUNDAY - timedelta(days=1))

    by_group = f"tags.tag_group_id IN [{tag_group.id}]"
    any_type = create_quota(unique_user, by_group, min_count=2, max_count=2)
    dinner = create_quota(unique_user, by_group, min_count=2, entry_type=PlanRulesType.dinner)

    weeks = get_status(api_client, unique_user, SUNDAY + timedelta(days=3), next_sunday)
    assert [(week["startDate"], week["endDate"]) for week in weeks] == [
        ("2023-02-19", "2023-02-25"),
        ("2023-02-26", "2023-03-04"),
    ]
    result = [{quota["quotaId"]: (quota["count"], quota["state"]) for quota in week["quotas"]} for week in weeks]
    assert result == [
        {str(any_type.id): (3, "above"), str(dinner.id): (2, "met")},
        {str(any_type.id): (1, "below"), str(dinner.id): (1, "below")},
    ]


@pytest.mark.parametrize("days", [-1, 367])
def test_status_rejects_invalid_range(api_client: TestClient, unique_user: TestUser, days: int):
    response = api_client.get(
        api_routes.households_mealplans_quotas_status,
        params={"start_date": str(SUNDAY), "end_date": str(SUNDAY + timedelta(days=days))},
        headers=unique_user.token,
    )
    assert response.status_code == 422


def test_random_meal_fills_minimum_first(api_client: TestClient, unique_user: TestUser):
    fish = create_tag(unique_user)
    fish_recipes = {str(create_recipe(unique_user, fish).id) for _ in range(2)}
    other = create_tag(unique_user)
    for _ in range(10):
        create_recipe(unique_user, other)
    unique_user.repos.group_meal_plan_rules.create(
        PlanRulesSave(
            group_id=UUID(unique_user.group_id),
            household_id=UUID(unique_user.household_id),
            day=PlanRulesDay.unset,
            entry_type=PlanRulesType.unset,
            query_filter_string=tag_filter(fish, other),
        )
    )
    create_quota(unique_user, tag_filter(fish), min_count=2, max_count=2)

    picked = []
    for i in range(7):
        response = random_meal(api_client, unique_user, SUNDAY + timedelta(days=i))
        assert response.status_code == 200
        picked.append(response.json()["recipeId"] in fish_recipes)
    assert picked == [True, True, False, False, False, False, False]

    # the next week starts over
    response = random_meal(api_client, unique_user, SUNDAY + timedelta(weeks=1))
    assert response.json()["recipeId"] in fish_recipes


def test_random_meal_never_exceeds_maximum(api_client: TestClient, unique_user: TestUser):
    meat = create_tag(unique_user)
    recipe = create_recipe(unique_user, meat)
    create_quota(unique_user, tag_filter(meat), max_count=1)
    unique_user.repos.group_meal_plan_rules.create(
        PlanRulesSave(
            group_id=UUID(unique_user.group_id),
            household_id=UUID(unique_user.household_id),
            day=PlanRulesDay.unset,
            entry_type=PlanRulesType.unset,
            query_filter_string=tag_filter(meat),
        )
    )

    response = random_meal(api_client, unique_user, SUNDAY)
    assert response.status_code == 200
    entry_id = response.json()["id"]
    assert random_meal(api_client, unique_user, SUNDAY + timedelta(days=6)).status_code == 404

    # the entry that gets replaced no longer counts
    response = random_meal(api_client, unique_user, SUNDAY, replaceEntryId=entry_id)
    assert response.status_code == 200
    assert response.json()["recipeId"] == str(recipe.id)


def test_random_meal_ignores_minimum_without_matching_recipe(api_client: TestClient, unique_user: TestUser):
    create_recipe(unique_user)
    create_quota(unique_user, f"tags.id IN [{uuid4()}]", min_count=1)
    assert random_meal(api_client, unique_user, SUNDAY).status_code == 200


def test_random_meal_ignores_quota_for_other_entry_type(api_client: TestClient, unique_user: TestUser):
    create_recipe(unique_user)
    create_quota(unique_user, 'created_at >= "2000-01-01"', max_count=0, entry_type=PlanRulesType.lunch)
    assert random_meal(api_client, unique_user, SUNDAY).status_code == 200
    assert random_meal(api_client, unique_user, SUNDAY, entryType="lunch").status_code == 404


def test_delete_household_with_quota(api_client: TestClient, unique_user: TestUser, admin_user: TestUser):
    response = api_client.post(
        api_routes.admin_households,
        json={"name": random_string(), "groupId": unique_user.group_id},
        headers=admin_user.token,
    )
    assert response.status_code == 201
    household_id = response.json()["id"]
    quota = unique_user.repos.meal_plan_quotas.create(
        PlanQuotaSave(
            name=random_string(),
            query_filter_string='name = "x"',
            min_count=1,
            group_id=UUID(unique_user.group_id),
            household_id=household_id,
        )
    )

    response = api_client.delete(api_routes.admin_households_item_id(household_id), headers=admin_user.token)
    assert response.status_code == 200
    assert quota.id not in {item.id for item in unique_user.repos.meal_plan_quotas.get_all()}
