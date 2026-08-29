import json

from alchify_realtime_test.models import RestaurantProfile
from alchify_realtime_test.profiles import ProfileStore


def test_profile_store_never_has_credentials(tmp_path):
    path = tmp_path / "profiles.json"
    store = ProfileStore(path)
    store.save([RestaurantProfile(
        name="Salinas",
        restaurant_id="caprichos-salinas",
        api_url="https://example.invalid",
        assets_dir="assets",
    )])
    raw = path.read_text(encoding="utf-8")
    assert "password" not in raw
    assert "token" not in raw
    assert store.load()[0].restaurant_id == "caprichos-salinas"

