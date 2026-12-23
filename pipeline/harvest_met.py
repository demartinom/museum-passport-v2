import requests
import time
from pathlib import Path

SEARCH_QUERY = "porcelain"
MET_DIR = Path(__file__).parent.parent / "data" / "raw" / "met"
NOT_FOUND_PATH = MET_DIR / "not_found.txt"


# Main function for making id API call
def get_with_retry(url: str, params: dict | None = None) -> requests.Response:
    for attempt in range(3):
        try:
            resp = requests.get(url, timeout=10, params=params)

            if resp.status_code == 404:
                return resp

            resp.raise_for_status()
            return resp

        except requests.RequestException as err:
            print(f"failed {url}: {err}")
            if attempt == 2:
                raise
            time.sleep(5 * 2**attempt)
    # Satisfy returning requestion.Response
    raise RuntimeError(f"get_with_retry made no attempts for {url}")


# Returns ID results from Met API call to then be individually called
def search_ids() -> list[int]:
    # Stores IDs from API calls
    all_ids = []

    # Offset that increases each loop
    offset = 0

    # Loops over Met API, increasing offset each loop
    while True:
        resp = get_with_retry(
            "https://collectionapi.metmuseum.org/public/collection/v1.1/search",
            params={
                "q": SEARCH_QUERY,
                "limit": 100,
                "offset": offset,
            },
        )
        data = resp.json()
        all_ids.extend(data["objectIDs"] or [])
        offset += 100
        time.sleep(0.5)
        if len(all_ids) >= data["total"]:
            break
    return all_ids


# Individual api call for specific object ID
def download_object(object_id: int, path: Path, not_found_path: Path) -> bool:
    # attemps API call 3 times before moving on to next ID
    for attempt in range(3):
        try:
            resp = requests.get(
                f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}",
                timeout=10,
            )
            # If item is not found, logged in notfound.txt
            if resp.status_code == 404:
                with open(not_found_path, "a") as f:
                    f.write(f"{object_id}\n")
                return False
            resp.raise_for_status()

            raw = resp.text
            path.write_text(raw)
            return True

        except requests.RequestException as err:
            print(f"failed {object_id}: {err}")
            time.sleep(2**attempt)
    return False


def main():
    item_count = 0
    MET_DIR.mkdir(parents=True, exist_ok=True)

    all_ids = search_ids()
    for object_id in all_ids:
        path = MET_DIR / f"{object_id}.json"
        if download_object(object_id, path, NOT_FOUND_PATH):
            item_count += 1
            print(f"Downloaded {item_count} records", end="\r", flush=True)
        time.sleep(0.5)

    print(f"Search found {len(all_ids)}, downloaded {item_count} Met records")


if __name__ == "__main__":
    main()
