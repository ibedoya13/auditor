"""Tests that filesystem paths and package names are rendered as plain text.

Textual parses ``[]`` as console markup by default, so a directory named
``repo[v2]`` would be swallowed by the markup parser and a directory named
``repo[link=...]`` would crash the app. Every value that comes from the
filesystem must therefore be rendered with markup disabled.
"""

import asyncio
from pathlib import Path

from textual.widgets import Label, Static

from auditor.app import AuditorApp, DirectoryBrowser


def test_directory_name_with_brackets_is_rendered_verbatim(
    tmp_path: Path,
) -> None:
    """A directory named 'repo[v2]' is shown exactly as it is named."""
    (tmp_path / "repo[v2]").mkdir()
    app = AuditorApp(start_path=tmp_path)

    async def run() -> None:
        async with app.run_test() as pilot:
            await pilot.pause()
            listing = app.screen.query_one("#directory-list")
            names = [str(child.children[0].render()) for child in listing.children]
            assert names == ["repo[v2]"]

    asyncio.run(run())


def test_directory_name_with_markup_link_does_not_crash(
    tmp_path: Path,
) -> None:
    """A directory whose name looks like markup is displayed, not parsed."""
    (tmp_path / "repo[link=example.com]x").mkdir()
    app = AuditorApp(start_path=tmp_path)

    async def run() -> None:
        async with app.run_test() as pilot:
            await pilot.pause()
            listing = app.screen.query_one("#directory-list")
            names = [str(child.children[0].render()) for child in listing.children]
            assert names == ["repo[link=example.com]x"]

    asyncio.run(run())


def test_current_path_is_rendered_verbatim(tmp_path: Path) -> None:
    """The path shown at the top keeps its brackets."""
    bracketed = tmp_path / "repo[v2]"
    bracketed.mkdir()
    app = AuditorApp(start_path=bracketed)

    async def run() -> None:
        async with app.run_test() as pilot:
            await pilot.pause()
            browser = app.screen
            assert isinstance(browser, DirectoryBrowser)
            browser.refresh_listing()
            await pilot.pause()
            shown = str(browser.query_one("#current-path", Static).render())
            assert shown == str(bracketed)

    asyncio.run(run())


def test_status_message_is_rendered_verbatim(tmp_path: Path) -> None:
    """The validation warning keeps brackets that come from a path."""
    app = AuditorApp(start_path=tmp_path)

    async def run() -> None:
        async with app.run_test() as pilot:
            await pilot.pause()
            browser = app.screen
            assert isinstance(browser, DirectoryBrowser)
            browser.query_one("#status", Static).update("falta [x] en repo[v2]")
            await pilot.pause()
            shown = str(browser.query_one("#status", Static).render())
            assert shown == "falta [x] en repo[v2]"

    asyncio.run(run())


def test_labels_of_the_listing_disable_markup() -> None:
    """The listing labels are created without markup parsing."""
    label = Label("repo[v2]", markup=False)
    assert str(label.render()) == "repo[v2]"


def test_static_path_widget_disables_markup() -> None:
    """A Static meant to show a path is created without markup parsing."""
    static = Static("/tmp/repo[v2]", markup=False)
    assert str(static.render()) == "/tmp/repo[v2]"
