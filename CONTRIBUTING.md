# Adding to Mirror

Mirror is Python's standard library, SQLite and plain JavaScript. There is nothing to install and nothing to build.

```
python cli.py serve              opens Mirror
python cli.py import             reads the exports in your data folder
python cli.py demo               fills an empty database with made-up data
python -m unittest               runs the tests
```

`--db PATH` in front of the command uses another database, which keeps your own data out of it while you work: `python cli.py --db demo.db demo`, then `python cli.py --db demo.db serve --port 8739`.

Restart the server after a change in Python or a new file in `web/`. Other changes in `web/` only need a reload.

To build the Docker image for both kinds of processor: `docker buildx build --platform linux/amd64,linux/arm64 -t NAME .` The `.dockerignore` only lets in what the app needs, so a new folder has to be added there and in the `Dockerfile`.

## Where things are

| Folder or file | What it holds |
| --- | --- |
| `sources/` | One reader for each service |
| `analysis/` | The calculations, one function for each page |
| `web/` | The pages |
| `store.py` | The database |
| `importer.py`, `server.py` | The import and the local site |
| `topics.py`, `sorting.py` | Everyday subjects, and how they grow with your own words |
| `tests/` | The tests, on made-up people |

## A service

A file in `sources/` with:

- `LABEL`, and `HOW`: link, steps, wait, and `get`, which says what arrives.
- `find(folder)`: one call to `exports(folder, has)` from `sources/__init__.py`, where `has` says which files prove that a download is from this service.
- `load(export, w)`: reads the files through `Box(export)`, which treats several zips as one. Use `w.add` for each thing, `w.place` for where it happened, `w.picture` for its photo and `w.measure` for a daily number. Call `w.step(done, total)` to show progress.

The shared pages then include it. A new kind of action goes in `DONE` in `analysis/common.py`, and a color in `web/ui.js`. If the service has a guide in `sources/later.py`, take it out there.

## A page

A function in `analysis/`, listed in `analysis/__init__.py`, and its layout in `web/`, listed in a section of `web/app.js`. Say in `FULL` in `analysis/frame.py` when it has something to show, so that it stays hidden for everyone else.

## Smaller things

- **A subject:** a line in `topics.py`, then import again.
- **A language:** an entry in `analysis/words.py`.
- **A set of colors:** a block in `web/themes.css` and its name in `LOOKS` in `web/settings.js`.
- **Logos:** `python logopack.py` rebuilds `logos.json.gz` from Simple Icons and Wikidata. It only asks about its own list, never about your data. `logos.py` matches names to it on your computer, and shows nothing when a name could mean two things.

## What to keep to

- **Work it out from the data.** No lists of games, people or places that only fit one person.
- **Test it against luck.** When a page tries many comparisons, use `sure` from `analysis/signs.py`.
- **Say when it's an estimate,** and never claim that one thing causes another.
- **Nothing leaves the computer.** The logo lookup is the only exception, and it stays off by default.
- **No real data** in tests, pictures or issues. `demo.py` and `tests/people.py` make people up.
