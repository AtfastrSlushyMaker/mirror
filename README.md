# Mirror

Your life, read back from the data services keep about you: searches, videos, messages, places, sleep, people, and what the algorithm shows you. It runs on your own computer, sends nothing anywhere unless you turn on the online logo lookup, and needs only Python 3.11 or newer.

![Home: five years of searches, videos and messages as one stream](docs/home.jpg)

| | |
| --- | --- |
| ![Your life: every day on a spiral](docs/life.jpg) | ![Songs: the ones you asked about, as a record you can spin](docs/songs.jpg) |
| ![Chats: a scale that tips to whoever writes more](docs/people.jpg) | ![Kinds of days: every day of a year, colored by what it looked like](docs/kinds.jpg) |
| ![What follows what: the app you open after another](docs/reflexes.jpg) | ![Graph: people, subjects and channels that belong together](docs/graph.jpg) |

Everything in these pictures is made up. You can see the same thing without any exports: start Mirror and press **Try it with made-up data**.

## Start

1. Run `python cli.py serve` and open http://127.0.0.1:8738. On Windows, `start.cmd` does both.
2. On the Connect page, press **Import** next to a service. The window shows how to ask that service for your data.
3. When the files have arrived, press **Choose files** and select everything you got from that service, however many parts it came in. Leave the zips closed and don't rename anything. The import starts by itself.

There is no folder to set up. Mirror copies the files you pick into its own folder, `Mirror` in your home folder unless you choose another one under "Where Mirror keeps your files", and recognises them by what is inside, not by name. If a part is missing it says which one. To update later, press **Update** and pick the newer files: your old data stays until the new import is finished, and nothing you already have is dropped without asking.

It reads Google Takeout, Facebook, Instagram, Messenger, Discord, TikTok, X, ChatGPT, Claude and Apple Health exports. With no exports yet, press **Try it with made-up data**.

You can also put the files in that folder by hand, in any subfolders, and run `python cli.py import`.

## What is kept private

- Exports are only read. Everything goes into `mirror.db` in your data folder. It holds your chats as text, so keep that file to yourself.
- Finished pages are kept in `mirror-pages.db` beside it, so they open at once. It holds the same private results, and it is rebuilt after an import or a change to the code.
- The site answers this computer only, opens the database read-only, and loads nothing from the internet, including the map. The one exception is off by default: Settings, "Look up logos online" (`logofind.py`) asks Wikidata and DuckDuckGo about names without a logo, never about people you talk to, call or have as friends, and saves the answers next to the database.
- From Apple Health only steps, distance, floors, activity rings, workouts and nights are taken. Heart, body, cycle, medicine and medical records are never read. For a workout with a route, one point from the middle is kept.
- Labelled passwords, tokens and wallet phrases are masked during import.
- `local/` holds personal settings and is never committed: `settings.json`, extra topics in `topics.json`, your own towns in `cities.json` (`[["Town", latitude, longitude]]`), `people.json` for merging accounts (`{"nickname": "Full name"}`), and `hide.json`, a list of more words that keep a search from being stored. Adult searches are never stored, for anyone.

## How sure it is

Relationship types, sleep, scrolling time and questions asked twice are estimates, and each page says what they rest on. You can move a person to another type; that choice stays in your browser.

Mirror looks different for everyone. The menu only holds pages your data can fill, starts with what you spend the most hours on, and takes its colors from the services you use. The line on Home is worked out from your records too.

Names of games, channels, songs and new interests are found in your data, not kept in a list, and the limits grow with how much you have. Topics start from a short list of everyday words in `topics.py`, the same for everyone. At every import `sorting.py` counts which of your own words keep appearing beside them, tests itself on lines it already knows, and only uses what it gets right often enough. No AI is involved. If a hobby of yours is missing, add it to `local/topics.json`.

## Adding to it

- A service: a file in `sources/` with `LABEL`, `HOW` (link, steps, wait, and `get`: what arrives), `find(folder)` and `load(export, w)`. `find` is one call to `exports(folder, has)` from `sources/__init__.py`, where `has` says which files prove that a download is from this service. `load` reads them through `Box(export)`, which treats several zips as one. Call `w.step(done, total)` to show progress. If the service has a guide in `sources/later.py`, take it out there. Use `w.add` for each thing, `w.place` for where it happened and `w.picture` for its photo. The shared pages then include it. A new kind of action goes in `DONE` in `analysis/common.py`, and a color in `web/ui.js`.
- A page: a function in `analysis/`, listed in `analysis/__init__.py`, and its layout in `web/`, listed in a section of `web/app.js`.
- Logos: `python logopack.py` rebuilds `logos.json.gz` from Simple Icons and Wikidata. It only ever asks about its own list, never about your data. `logos.py` matches names to the pack on your computer, and shows nothing when a name could mean two things.
- A language: an entry in `analysis/words.py`.
- A topic: a line in `topics.py`, then import again.
- A set of colors: a block in `web/themes.css` and its name in `LOOKS` in `web/settings.js`.

Tests: `python -m unittest`.

## Good to know

Mirror was built and tested on Windows. It should run on macOS and Linux too, but that hasn't been tried yet. Services change their exports now and then, so if a file isn't recognised, open an issue with the name of the service and the names of the files inside, never the files themselves.

## License

MIT, see `LICENSE`. Work by others that comes with Mirror, and its licenses, is in `NOTICE`.
