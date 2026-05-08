from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

import models

router = APIRouter(prefix="/api")


class NoteCreate(BaseModel):
    title: str
    content: str = ""
    tags: list[str] = []


class NoteUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    tags: list[str] | None = None


class TagCreate(BaseModel):
    name: str


@router.get("/notes")
def get_notes(tag: str | None = Query(None), search: str | None = Query(None)):
    return models.list_notes(tag=tag, search=search)


@router.post("/notes")
def create_note(body: NoteCreate):
    return models.create_note(title=body.title, content=body.content, tag_names=body.tags)


@router.get("/notes/{note_id}")
def get_note(note_id: str):
    note = models.get_note(note_id)
    if not note:
        raise HTTPException(404, "Note not found")
    return note


@router.put("/notes/{note_id}")
def update_note(note_id: str, body: NoteUpdate):
    note = models.update_note(
        note_id,
        title=body.title,
        content=body.content,
        tag_names=body.tags
    )
    if not note:
        raise HTTPException(404, "Note not found")
    return note


@router.delete("/notes/{note_id}")
def delete_note(note_id: str):
    if not models.delete_note(note_id):
        raise HTTPException(404, "Note not found")
    return {"ok": True}


@router.get("/tags")
def get_tags():
    return models.list_tags()


@router.post("/tags")
def create_tag(body: TagCreate):
    tag = models.create_tag(body.name)
    if not tag:
        raise HTTPException(409, "Tag already exists")
    return tag


@router.delete("/tags/{tag_id}")
def delete_tag(tag_id: int):
    if not models.delete_tag(tag_id):
        raise HTTPException(404, "Tag not found")
    return {"ok": True}
