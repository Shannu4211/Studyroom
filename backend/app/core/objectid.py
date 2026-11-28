from bson import ObjectId
from fastapi import HTTPException, status


def parse_object_id(value: str, label: str = "Item") -> ObjectId:
    """Turn a path-param string into an ObjectId. A bad id gives 404, not 500."""
    if not ObjectId.is_valid(value):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} not found")
    return ObjectId(value)


async def get_owned(collection, id_str: str, user: dict, label: str) -> dict:
    """Find one document by id that belongs to this user, or raise 404.

    Another user's document also gives 404 (not 403), so ids can't be probed.
    """
    oid = parse_object_id(id_str, label)
    doc = await collection.find_one({"_id": oid, "user_id": user["_id"]})
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} not found")
    return doc
