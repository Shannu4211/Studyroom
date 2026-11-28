from fastapi import HTTPException, status

from app.core.objectid import get_owned


async def resolve_topic_subject(db, user: dict, subject_id: str | None, topic_id: str | None):
    """Check that a subject / topic given by the client belong to this user.

    Returns (subject_oid, topic_oid). If only a topic is given, its subject is filled in.
    Used by notes, study sessions and resources.
    """
    topic = await get_owned(db.topics, topic_id, user, "Topic") if topic_id else None
    subject = await get_owned(db.subjects, subject_id, user, "Subject") if subject_id else None
    if topic and subject and topic["subject_id"] != subject["_id"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That topic is not in that subject")
    subject_oid = subject["_id"] if subject else (topic["subject_id"] if topic else None)
    return subject_oid, (topic["_id"] if topic else None)


async def link_changes(db, user: dict, doc: dict, sent: dict) -> dict | None:
    """For an edit (PATCH): the new subject/topic of `doc` from what the client sent.

    Returns {"subject_id": ..., "topic_id": ...}, or None if the client didn't touch the links.
    null means "unlink". Moving to another subject (or to none) drops the old topic,
    unless a new topic is sent too.
    """
    if "subject_id" not in sent and "topic_id" not in sent:
        return None
    old_subject = str(doc["subject_id"]) if doc.get("subject_id") else None
    old_topic = str(doc["topic_id"]) if doc.get("topic_id") else None
    new_subject = sent["subject_id"] if "subject_id" in sent else old_subject
    new_topic = sent["topic_id"] if "topic_id" in sent else old_topic
    if "subject_id" in sent and "topic_id" not in sent and new_subject != old_subject:
        new_topic = None
    subject_oid, topic_oid = await resolve_topic_subject(db, user, new_subject, new_topic)
    return {"subject_id": subject_oid, "topic_id": topic_oid}
