"""Populate the Twelve Days sample project with twelve independent chunks."""

from pathlib import Path

from writer_sketchbook.projects import ProjectCatalog
from writer_sketchbook.repository import SQLiteRepository
from writer_sketchbook.session import WritingSession


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROJECT_NAME = "12 days of christmas"

DAYS = [
    (
        "Day 01",
        "On the first day of Christmas\n"
        "my true love sent to me\n"
        "a partridge in a pear tree.",
    ),
    (
        "Day 02",
        "On the second day of Christmas,\n"
        "my true love sent to me\n"
        "Two turtle doves,\n"
        "and a partridge in a pear tree.",
    ),
    (
        "Day 03",
        "On the third day of Christmas,\n"
        "my true love sent to me\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 04",
        "On the fourth day of Christmas,\n"
        "my true love sent to me\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 05",
        "On the fifth day of Christmas,\n"
        "my true love sent to me\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 06",
        "On the sixth day of Christmas,\n"
        "my true love sent to me\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 07",
        "On the seventh day of Christmas,\n"
        "my true love sent to me\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 08",
        "On the eighth day of Christmas,\n"
        "my true love sent to me\n"
        "Eight maids a-milking,\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 09",
        "On the ninth day of Christmas,\n"
        "my true love sent to me\n"
        "Nine ladies dancing,\n"
        "Eight maids a-milking,\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 10",
        "On the tenth day of Christmas,\n"
        "my true love sent to me\n"
        "Ten lords a-leaping,\n"
        "Nine ladies dancing,\n"
        "Eight maids a-milking,\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 11",
        "On the eleventh day of Christmas,\n"
        "my true love sent to me\n"
        "Eleven pipers piping,\n"
        "Ten lords a-leaping,\n"
        "Nine ladies dancing,\n"
        "Eight maids a-milking,\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
    (
        "Day 12",
        "On the twelfth day of Christmas,\n"
        "my true love sent to me\n"
        "Twelve drummers drumming,\n"
        "Eleven pipers piping,\n"
        "Ten lords a-leaping,\n"
        "Nine ladies dancing,\n"
        "Eight maids a-milking,\n"
        "Seven swans a-swimming,\n"
        "Six geese a-laying,\n"
        "Five golden rings,\n"
        "Four calling birds,\n"
        "Three French hens,\n"
        "Two turtle doves,\n"
        "And a partridge in a pear tree.",
    ),
]


def main() -> None:
    catalog = ProjectCatalog(PROJECT_ROOT / "data" / "projects")
    project = next(
        (
            candidate
            for candidate in catalog.list()
            if candidate.name.casefold() == PROJECT_NAME.casefold()
        ),
        None,
    )
    if project is None:
        project = catalog.create(PROJECT_NAME)

    repository = SQLiteRepository(catalog.database_path(project))
    session = WritingSession(repository)
    by_title = {clip.title: clip for clip in session.clips}

    for title, body in DAYS:
        clip = by_title.get(title)
        if clip is None:
            clip = session.create_chunk()
            session.update_title(title)
            session.finish_title()
            by_title[title] = clip
        session.open_clip(clip.id)
        session.update_body(body)

    print(
        f"Seeded {len(DAYS)} chunks into {project.name}; "
        f"sequence placements: {len(session.placements)}"
    )
    repository.close()


if __name__ == "__main__":
    main()
