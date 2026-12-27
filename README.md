<p align="center"><img src="web/logo.svg" width="112" alt="Mirror's logo: a solid circle overlapping its own outline"></p>

<h1 align="center">Mirror</h1>

<p align="center">Google, Instagram, Discord and the others will give you a copy of everything they keep about you. It arrives as zips that nobody opens. Mirror turns them into a website about your life that you can click through.</p>

<p align="center">It runs on your own computer, needs only Python or Docker, and works everything out with plain calculations. There is no account, no cloud and no AI.</p>

<p align="center"><img src="docs/mirror-tour.webp" alt="A tour of Mirror: years of searches and messages as a stream, every day on a spiral, songs as a record, days sorted by kind, and a graph of what belongs together"></p>

<p align="center"><em>Everything in these pictures is made up.</em></p>

## Try it in a minute

### With Docker

You don't need the source code. One command downloads Mirror and starts it:

```
docker run -d --name mirror -p 127.0.0.1:8738:8738 -v mirror:/data malekbsaissa/mirror
```

Or save this as `compose.yaml` in an empty folder and run `docker compose up -d` there:

```yaml
name: mirror

services:
  mirror:
    image: malekbsaissa/mirror
    container_name: mirror
    ports:
      - "127.0.0.1:8738:8738"   # keep 127.0.0.1, so only this computer can open it
    volumes:
      - mirror:/data            # your exports and the database
    restart: unless-stopped

volumes:
  mirror:
    name: mirror
```

Then open http://localhost:8738 and press **Try it with made-up data** to look around without any files of your own. The image works on Intel, AMD and ARM, so also on Macs with an Apple chip.

Keep `127.0.0.1` in either one. Without it, others on your network could reach your data.

<details>
<summary>Stop, update or remove it</summary>

| | With compose | With the single command |
| --- | --- | --- |
| Stop | `docker compose stop` | `docker stop mirror` |
| Start again | `docker compose start` | `docker start mirror` |
| Update | `docker compose pull`, then `docker compose up -d` | `docker pull malekbsaissa/mirror`, then `docker rm -f mirror`, then the command from above |
| Remove, keep your data | `docker compose down` | `docker rm -f mirror` |
| Remove with all your data | `docker compose down -v` | `docker rm -f mirror`, then `docker volume rm mirror` |

Mirror takes the time zone from the first browser that opens it. To choose one yourself, add `-e TZ=Europe/Paris` to the command, or `environment: [TZ=Europe/Paris]` under `image` in the file, before you import anything.

</details>

### With Python

You need [Python](https://www.python.org/downloads/) 3.11 or newer. There is nothing else to install.

```
git clone https://github.com/AtfastrSlushyMaker/mirror.git
cd mirror
python cli.py serve
```

Open http://127.0.0.1:8738.

On Windows you can also download the zip from the green **Code** button, unpack it and double-click `start.cmd`.

## What it can tell you

| | |
| --- | --- |
| ![An equaliser with a column for every month](docs/spotify.jpg) **Spotify.** Your music month by month, and the artists you left behind. | ![A slide with the most played artist of the year](docs/wrapped.jpg) **Wrapped.** One year as a film, from every service together. |
| ![A scale that tips to whoever writes more](docs/people.jpg) **Chats.** Who writes more, you or them, in every chat. | ![The app that follows another](docs/reflexes.jpg) **What follows what.** The thing you open right after something else. |
| ![Activity rings on a dial of days](docs/fitness.jpg) **Fitness.** Rings, workouts, and what else you did on your stillest days. | ![Songs as grooves of a record](docs/songs.jpg) **Songs.** The ones you stopped to name, and came back to. |
| ![A year of days, colored by kind](docs/kinds.jpg) **Kinds of days.** The few shapes your days take. | ![People, subjects, channels and artists in circles](docs/graph.jpg) **Graph.** The people, subjects, channels and artists that belong together. |

There are more pages: sleep, places and trips, games, channels, interests over the years, what the algorithm shows you against what you like, which companies target you, and one for each service. Almost everything can be clicked, down to the single record behind a number.

**It looks different for everyone.** The menu only holds pages your data can fill, starts with what you spend the most hours on, and takes its colors from the services you use.

## Use your own data

1. On the **Connect** page, press **Import** next to a service. The window shows where to click to ask for your data.
2. When it has arrived, press **Choose files** and select everything that service gave you. Leave the zips closed and don't rename them.
3. The import starts by itself. If a part is missing, Mirror says which one.

| Service | What arrives | How long it takes |
| --- | --- | --- |
| [Google](https://takeout.google.com/), with YouTube, Maps, Play and Fit | Numbered zips of about 2 GB | Minutes to a day |
| [Facebook](https://accountscenter.facebook.com/) | One zip, or ten and more | Minutes to a few days |
| [Instagram](https://accountscenter.instagram.com/) | One zip or several | Minutes to a few days |
| [Messenger](https://www.messenger.com/), encrypted chats | One zip | Minutes |
| [Discord](https://support.discord.com/hc/en-us/articles/360004027692) | One zip | Up to 30 days |
| [TikTok](https://www.tiktok.com/setting) | One small zip | A few days |
| [X](https://x.com/settings/account) | One zip | A day or more |
| [ChatGPT](https://chatgpt.com/) | One zip | Minutes to a day |
| [Claude](https://claude.ai/settings) | Several small zips | Minutes to a day |
| [Apple Health](https://support.apple.com/guide/iphone/iph5ede58c3d/ios) | One zip, from your iPhone | Minutes |
| [Spotify](https://www.spotify.com/account/privacy/), extended streaming history | One zip | Up to 30 days |

> [!IMPORTANT]
> For Google, change **My Activity** from HTML to **JSON** before you create the export. For Facebook and Instagram, choose **JSON** and **All time**. Google, Facebook and Instagram also need to be set to English while you ask. The window in Mirror shows every step.

One service is enough to start. To update later, press **Update** and pick the newer files. Your old data stays until the new import is finished, and nothing is dropped without asking.

## Privacy

- **It stays on your computer.** Only this computer can open the site, and it loads nothing from the internet, not even the map.
- **One exception, off by default.** The setting **Look up logos online** asks Wikidata and DuckDuckGo about names that have no logo yet, such as a game or a company. It never asks about the people you talk to.
- **Your exports are only read.** What Mirror takes from them goes into `mirror.db`, in the folder `Mirror` in your home folder, or in the Docker volume. `mirror-pages.db` beside it holds finished pages.
- **Some things are left out.** Passwords and tokens with a label are masked, and searches with adult words are not stored. From Apple Health it only takes steps, distance, floors, rings, workouts and nights, never heart, cycle, medicine or medical records. From Spotify it never takes your IP address, name or payments.

> [!WARNING]
> `mirror.db` holds your chats as readable text and is not encrypted. Don't share it, and don't keep it in a folder that syncs to a place others can open.

## How far to trust it

Mirror counts, compares and tests. It never asks a language model what your life means.

- **Estimates say so.** Nobody recorded your sleep or how close you are to someone. Those are worked out from traces, and each page says from which ones.
- **Links are tested against luck.** When Mirror compares many things, some will match by accident. It corrects for how many it tried, so few of those get through, but a weak link can still be chance.
- **Going together is not causing.** Mirror tells you that two things happen on the same days, not why.
- **You can correct it.** Move a person to another kind of relationship, and it stays that way in your browser.

## Make it yours

Settings has themes, backgrounds and motion. A few files in the folder `local/` (`/data/local` in Docker) go further, and none of them ever reach GitHub:

| File | What it does |
| --- | --- |
| `topics.json` | Adds subjects Mirror doesn't know, such as a hobby |
| `people.json` | Merges two accounts of one person: `{"nickname": "Full name"}` |
| `cities.json` | Adds your own towns: `[["Town", latitude, longitude]]` |
| `hide.json` | A list of words. Searches with one of them are not stored |

All but `cities.json` work from the next import on.

## Something doesn't work?

- **A file isn't recognised.** Services change their exports now and then. [Open an issue](https://github.com/AtfastrSlushyMaker/mirror/issues) with the name of the service and the names of the files inside the zip. **Never attach the files themselves.**
- **macOS and Linux.** Mirror was built on Windows. The tests also pass on Linux. Nobody has tried it on a Mac yet, so a report is welcome.
- **The first page is slow after an import.** Mirror works everything out once, then keeps it.

Want to add a service, a page or a language? See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE). Work by others that comes with Mirror is listed in [NOTICE](NOTICE). Mirror is not connected to any of the services it reads.
